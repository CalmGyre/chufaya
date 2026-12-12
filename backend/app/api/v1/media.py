"""媒体直传预签名模块路由控制器（/api/v1/media）。"""

from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, status

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.exceptions import AppException, ErrorCode
from app.core.rate_limit import rate_limit
from app.core.storage import (
    ALLOWED_AUDIO_MIMES,
    ALLOWED_IMAGE_MIMES,
    storage_client,
)
from app.models.user import User
from app.schemas.common import ApiResponse, success_response
from app.schemas.media import MediaPresignRequest, MediaPresignResponse, PresignFileItem

router = APIRouter(prefix="/media", tags=["Media"])

MAX_PRESIGN_BATCH_SIZE = 50


def _build_scene_prefix(user_id: int, scene: str, trip_id: int | None) -> str:
    if scene == "trip_photo":
        if trip_id is None:
            raise AppException(
                code=ErrorCode.VALIDATION_ERROR,
                message="scene=trip_photo 时必须提供 trip_id",
                http_status=400,
            )
        return f"u/{user_id}/t/{trip_id}"
    if scene == "avatar":
        return f"u/{user_id}/avatar"
    if scene == "guide_cover":
        return f"u/{user_id}/guide-cover"
    if scene == "voice_audio":
        return f"u/{user_id}/voice"
    return f"u/{user_id}/photo-wall"


@router.post(
    "/presign",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[MediaPresignResponse],
    summary="批量获取 S3/OSS/MinIO 预签名直传 URL（含大小与类型强校验）",
    dependencies=[Depends(rate_limit(scope="media_presign", max_requests=60, window_seconds=60))],
)
async def create_media_presign_urls(
    payload: MediaPresignRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse[MediaPresignResponse]:
    if len(payload.files) > MAX_PRESIGN_BATCH_SIZE:
        raise AppException(
            code=ErrorCode.PHOTO_LIMIT_EXCEEDED,
            message=f"单次预签名申请数量不能超过 {MAX_PRESIGN_BATCH_SIZE} 个",
            http_status=400,
        )

    is_audio_scene = payload.scene == "voice_audio"
    allowed_mimes = ALLOWED_AUDIO_MIMES if is_audio_scene else ALLOWED_IMAGE_MIMES
    max_file_size = (
        settings.MAX_UPLOAD_AUDIO_BYTES if is_audio_scene else settings.MAX_UPLOAD_IMAGE_BYTES
    )
    prefix = _build_scene_prefix(current_user.id, payload.scene, payload.trip_id)
    expires_in = settings.S3_PRESIGN_EXPIRE_SECONDS

    items: list[PresignFileItem] = []
    for file_item in payload.files:
        mime = file_item.mime_type.lower()
        ext = allowed_mimes.get(mime)
        if ext is None:
            raise AppException(
                code=ErrorCode.UNSUPPORTED_MEDIA_TYPE,
                message=f"不支持的媒体文件格式：{file_item.mime_type}",
                http_status=400,
            )

        if file_item.file_size is not None and file_item.file_size > max_file_size:
            limit_mb = max_file_size // (1024 * 1024)
            raise AppException(
                code=ErrorCode.VALIDATION_ERROR,
                message=f"文件大小超过 {limit_mb}MB 限制，请压缩后再上传",
                http_status=400,
            )

        file_token = uuid4().hex[:16]
        object_key = f"{prefix}/{file_token}.{ext}"
        upload_url = storage_client.generate_presigned_put_url(
            object_key=object_key,
            content_type=mime,
            expires_in=expires_in,
            content_length=file_item.file_size,
        )

        need_thumb = file_item.need_thumb and not is_audio_scene
        thumb_key: str | None = None
        thumb_upload_url: str | None = None
        if need_thumb:
            thumb_key = f"{prefix}/{file_token}_thumb.{ext}"
            thumb_upload_url = storage_client.generate_presigned_put_url(
                object_key=thumb_key,
                content_type=mime,
                expires_in=expires_in,
            )

        items.append(
            PresignFileItem(
                client_asset_id=file_item.client_asset_id,
                object_key=object_key,
                upload_url=upload_url,
                public_url=storage_client.build_public_url(object_key),
                thumb_key=thumb_key,
                thumb_upload_url=thumb_upload_url,
                thumb_public_url=storage_client.build_public_url(thumb_key),
                max_file_size=max_file_size,
                expires_in=expires_in,
            )
        )

    return success_response(
        data=MediaPresignResponse(items=items),
        request_id=getattr(request.state, "request_id", None),
    )
