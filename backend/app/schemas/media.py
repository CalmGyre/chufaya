"""媒体直传预签名模块请求与响应 Schema（对齐 docs/API.md 3.2 节）。"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator
from pydantic_core import PydanticCustomError

MediaScene = Literal["photo_wall", "trip_photo", "avatar", "guide_cover", "voice_audio"]


class PresignFileInput(BaseModel):
    """单个待上传媒体文件预签名入参。"""

    client_asset_id: str = Field(..., min_length=1, max_length=128, description="端侧资源唯一标识")
    mime_type: str = Field(..., min_length=3, max_length=64, description="文件 MIME 类型")
    file_size: int | None = Field(
        default=None,
        ge=1,
        le=20 * 1024 * 1024,
        description="待上传文件字节数（用于服务端前置大小校验）",
    )
    need_thumb: bool = Field(default=True, description="是否同时申请缩略图上传 URL")

    @field_validator("client_asset_id", "mime_type")
    @classmethod
    def strip_required(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise PydanticCustomError("blank_text", "必填字段不能为空")
        return stripped


class MediaPresignRequest(BaseModel):
    """批量申请对象存储预签名上传 URL 请求体（POST /api/v1/media/presign）。"""

    scene: MediaScene = Field(
        default="photo_wall",
        description="上传业务场景：photo_wall / trip_photo / avatar / guide_cover / voice_audio",
    )
    trip_id: int | None = Field(default=None, ge=1, description="旅程 ID（scene=trip_photo 时必填）")
    files: list[PresignFileInput] = Field(
        ...,
        min_length=1,
        max_length=100,
        description="待申请上传链接的文件列表（单次最多 50 个）",
    )


class PresignFileItem(BaseModel):
    """单个媒体文件的预签名直传信息。"""

    client_asset_id: str
    object_key: str
    upload_url: str
    public_url: str | None = None
    thumb_key: str | None = None
    thumb_upload_url: str | None = None
    thumb_public_url: str | None = None
    max_file_size: int
    expires_in: int


class MediaPresignResponse(BaseModel):
    """批量预签名直传响应体。"""

    items: list[PresignFileItem] = Field(default_factory=list)
