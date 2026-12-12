"""旅游攻略管理、语音写攻略（AI 润色 / 云端 ASR）与公开分享路由控制器（/api/v1/guides）。"""

import base64
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.exceptions import AppException, ErrorCode
from app.core.rate_limit import rate_limit
from app.models.user import User
from app.schemas.common import ApiResponse, PageData, success_response
from app.schemas.guide import (
    AppendVoiceSegmentRequest,
    AudioTranscribeResponse,
    CreateGuideRequest,
    DeleteGuideResponse,
    GuideDetailItem,
    GuideShareResponse,
    GuideSourceType,
    GuideStatus,
    GuideSummaryItem,
    TranscribeAudioRequest,
    UpdateGuideRequest,
    VoiceGuidePreviewResponse,
    VoiceGuideRequest,
)
from app.services.guide_service import GuideService

router = APIRouter(prefix="/guides", tags=["Guides"])


def _get_guide_service(db: Annotated[AsyncSession, Depends(get_db)]) -> GuideService:
    return GuideService(db=db)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[GuideDetailItem],
    summary="手动创建旅游攻略",
)
async def create_guide(
    payload: CreateGuideRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GuideService, Depends(_get_guide_service)],
) -> ApiResponse[GuideDetailItem]:
    data = await service.create_guide(current_user.id, payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.post(
    "/voice",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[VoiceGuidePreviewResponse],
    summary="语音写攻略（支持可选 AI LLM 智能润色或本地规则引擎）",
    dependencies=[Depends(rate_limit(scope="guides_voice", max_requests=60, window_seconds=60))],
)
async def create_guide_from_voice(
    payload: VoiceGuideRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GuideService, Depends(_get_guide_service)],
) -> ApiResponse[VoiceGuidePreviewResponse]:
    data = await service.create_from_voice(current_user.id, payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.post(
    "/transcribe-audio",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[AudioTranscribeResponse],
    summary="云端 ASR 录音转文字（需配置 ASR_API_KEY）",
    dependencies=[Depends(rate_limit(scope="guides_asr", max_requests=30, window_seconds=60))],
)
async def transcribe_audio_file(
    payload: TranscribeAudioRequest,
    request: Request,
    _current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GuideService, Depends(_get_guide_service)],
) -> ApiResponse[AudioTranscribeResponse]:
    raw_b64 = payload.audio_base64.split(",", 1)[-1].strip()
    try:
        audio_bytes = base64.b64decode(raw_b64, validate=True)
    except Exception as exc:
        raise AppException(
            code=ErrorCode.VALIDATION_ERROR,
            message="音频 Base64 编码格式非法",
            http_status=400,
        ) from exc
    data = await service.transcribe_audio(
        audio_bytes=audio_bytes,
        filename=payload.filename,
        content_type=payload.mime_type,
    )
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.get(
    "/shared/{share_code}",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[GuideDetailItem],
    summary="免登录查看好友分享的已发布旅游攻略",
)
async def get_shared_guide(
    share_code: Annotated[str, Path(min_length=4, max_length=32)],
    request: Request,
    service: Annotated[GuideService, Depends(_get_guide_service)],
) -> ApiResponse[GuideDetailItem]:
    data = await service.get_shared_guide(share_code)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[PageData[GuideSummaryItem]],
    summary="分页查询个人旅游攻略列表",
)
async def list_guides(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GuideService, Depends(_get_guide_service)],
    city: Annotated[str | None, Query(max_length=50, description="按城市筛选")] = None,
    guide_status: Annotated[GuideStatus | None, Query(alias="status", description="draft 或 published")] = None,
    source_type: Annotated[GuideSourceType | None, Query(description="manual 或 voice")] = None,
    q: Annotated[str | None, Query(max_length=100, description="标题/城市/正文关键词")] = None,
    page: Annotated[int, Query(ge=1, le=1000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> ApiResponse[PageData[GuideSummaryItem]]:
    data = await service.list_guides(
        current_user.id,
        city=city,
        status=guide_status,
        source_type=source_type,
        q=q,
        page=page,
        page_size=page_size,
    )
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.get(
    "/{guide_id}",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[GuideDetailItem],
    summary="获取旅游攻略详情",
)
async def get_guide_detail(
    guide_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GuideService, Depends(_get_guide_service)],
) -> ApiResponse[GuideDetailItem]:
    data = await service.get_guide_detail(current_user.id, guide_id)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.post(
    "/{guide_id}/share",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[GuideShareResponse],
    summary="生成攻略公开只读分享码（自动设为已发布）",
)
async def share_guide(
    guide_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GuideService, Depends(_get_guide_service)],
) -> ApiResponse[GuideShareResponse]:
    data = await service.create_share_link(current_user.id, guide_id)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.patch(
    "/{guide_id}",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[GuideDetailItem],
    summary="编辑旅游攻略、插图或切换发布状态",
)
async def update_guide(
    guide_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    payload: UpdateGuideRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GuideService, Depends(_get_guide_service)],
) -> ApiResponse[GuideDetailItem]:
    data = await service.update_guide(current_user.id, guide_id, payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.post(
    "/{guide_id}/append-voice",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[GuideDetailItem],
    summary="向已有旅游攻略追加一段语音口述内容",
)
async def append_voice_to_guide(
    guide_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    payload: AppendVoiceSegmentRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GuideService, Depends(_get_guide_service)],
) -> ApiResponse[GuideDetailItem]:
    data = await service.append_voice_segment(current_user.id, guide_id, payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.delete(
    "/{guide_id}",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[DeleteGuideResponse],
    summary="删除旅游攻略（软删除）",
)
async def delete_guide(
    guide_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GuideService, Depends(_get_guide_service)],
) -> ApiResponse[DeleteGuideResponse]:
    data = await service.delete_guide(current_user.id, guide_id)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))
