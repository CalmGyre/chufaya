"""S3 兼容对象存储（OSS / COS / MinIO）安全封装与媒体 Key 校验。"""

import re
from typing import Any

import boto3
from botocore.config import Config

from app.core.config import settings
from app.core.exceptions import AppException, ErrorCode

MEDIA_KEY_PATTERN = re.compile(r"^[A-Za-z0-9/_\-.]{1,255}$")

ALLOWED_IMAGE_MIMES: dict[str, str] = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/heic": "heic",
}

ALLOWED_AUDIO_MIMES: dict[str, str] = {
    "audio/mp4": "m4a",
    "audio/x-m4a": "m4a",
    "audio/mpeg": "mp3",
    "audio/webm": "webm",
    "audio/wav": "wav",
    "audio/ogg": "ogg",
}

ALL_ALLOWED_UPLOAD_MIMES: dict[str, str] = {**ALLOWED_IMAGE_MIMES, **ALLOWED_AUDIO_MIMES}


def validate_media_key_format(key: str) -> str:
    """校验对象存储 Key 合法性，防止路径穿越、协议注入与查询串污染。"""
    stripped = key.strip()
    if (
        not stripped
        or stripped.startswith("/")
        or ".." in stripped
        or "//" in stripped
        or not MEDIA_KEY_PATTERN.fullmatch(stripped)
    ):
        raise ValueError("媒体对象 Key 格式非法，仅支持安全路径字符且禁止路径穿越")
    return stripped


def assert_user_owned_media_key(user_id: int, key: str | None) -> str | None:
    """强校验对象存储 Key 必须归属当前用户命名空间 u/{user_id}/，防跨用户对象引用越权。"""
    if key is None:
        return None
    try:
        cleaned = validate_media_key_format(key)
    except ValueError as exc:
        raise AppException(
            code=ErrorCode.VALIDATION_ERROR,
            message=str(exc),
            http_status=400,
        ) from exc

    expected_prefix = f"u/{user_id}/"
    if not cleaned.startswith(expected_prefix):
        raise AppException(
            code=ErrorCode.FORBIDDEN,
            message="无权引用非当前账号归属的媒体文件",
            http_status=403,
        )
    return cleaned


class StorageClient:
    """统一 S3 协议对象存储客户端，用于生成直传预签名 URL 与拼接访问链接。"""

    def __init__(self) -> None:
        self._client: Any | None = None

    @property
    def client(self) -> Any:
        if self._client is None:
            self._client = boto3.client(
                "s3",
                endpoint_url=settings.S3_ENDPOINT_URL or None,
                aws_access_key_id=settings.S3_ACCESS_KEY,
                aws_secret_access_key=settings.S3_SECRET_KEY,
                region_name=settings.S3_REGION,
                config=Config(signature_version="s3v4"),
            )
        return self._client

    def generate_presigned_put_url(
        self,
        object_key: str,
        content_type: str = "image/jpeg",
        expires_in: int | None = None,
        content_length: int | None = None,
    ) -> str:
        """生成前端直传 PUT 预签名 URL（强制 MIME 白名单、Key 合法性与大小约束）。"""
        normalized_mime = content_type.strip().lower()
        if normalized_mime not in ALL_ALLOWED_UPLOAD_MIMES:
            raise AppException(
                code=ErrorCode.UNSUPPORTED_MEDIA_TYPE,
                message=f"不支持的上传文件类型：{content_type}",
                http_status=400,
            )

        try:
            safe_key = validate_media_key_format(object_key)
        except ValueError as exc:
            raise AppException(
                code=ErrorCode.VALIDATION_ERROR,
                message=str(exc),
                http_status=400,
            ) from exc

        max_bytes = (
            settings.MAX_UPLOAD_IMAGE_BYTES
            if normalized_mime in ALLOWED_IMAGE_MIMES
            else settings.MAX_UPLOAD_AUDIO_BYTES
        )
        if content_length is not None and not (1 <= content_length <= max_bytes):
            limit_mb = max_bytes // (1024 * 1024)
            raise AppException(
                code=ErrorCode.VALIDATION_ERROR,
                message=f"文件大小超出限制（最大允许 {limit_mb}MB）",
                http_status=400,
            )

        ttl = expires_in or settings.S3_PRESIGN_EXPIRE_SECONDS
        params: dict[str, Any] = {
            "Bucket": settings.S3_BUCKET,
            "Key": safe_key,
            "ContentType": normalized_mime,
        }
        if content_length is not None:
            params["ContentLength"] = content_length

        try:
            return self.client.generate_presigned_url(
                ClientMethod="put_object",
                Params=params,
                ExpiresIn=ttl,
            )
        except Exception as exc:
            raise AppException(
                code=ErrorCode.STORAGE_PRESIGN_FAILED,
                message="对象存储预签名生成失败，请稍后重试",
                http_status=502,
            ) from exc

    def build_public_url(self, object_key: str | None) -> str | None:
        """根据对象存储 Key 拼接完整可访问 URL。"""
        if not object_key:
            return None
        base = settings.S3_PUBLIC_BASE_URL.rstrip("/")
        key = object_key.lstrip("/")
        return f"{base}/{key}"


storage_client = StorageClient()
