"""城市旅行照片墙存档模块请求与响应 Schema。"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator
from pydantic_core import PydanticCustomError

from app.core.storage import validate_media_key_format

MAX_PHOTO_FILE_SIZE_BYTES = 10 * 1024 * 1024


class ArchivePhotoInput(BaseModel):
    """单张照片墙存档入参。"""

    object_key: str = Field(..., min_length=1, max_length=255, description="高清展示图对象存储 Key")
    thumb_key: str = Field(..., min_length=1, max_length=255, description="缩略图对象存储 Key")
    title: str | None = Field(default=None, max_length=100, description="照片标题")
    caption: str | None = Field(default=None, max_length=500, description="照片背后的故事/备注")
    location_name: str | None = Field(default=None, max_length=120, description="拍摄景点/地点名")
    taken_at: datetime | None = Field(default=None, description="拍摄时间（ISO 8601）")
    lng: float | None = Field(default=None, description="拍摄经度")
    lat: float | None = Field(default=None, description="拍摄纬度")
    coord_type: Literal["gcj02", "wgs84"] = Field(default="gcj02", description="输入坐标系")
    width: int | None = Field(default=None, ge=1, le=20000, description="展示图宽度（px）")
    height: int | None = Field(default=None, ge=1, le=20000, description="展示图高度（px）")
    file_size: int | None = Field(
        default=None,
        ge=1,
        le=MAX_PHOTO_FILE_SIZE_BYTES,
        description="文件大小（Bytes，最大 10MB）",
    )
    mime_type: str = Field(default="image/jpeg", max_length=32, description="MIME 类型")
    tags: list[str] | None = Field(default=None, max_length=10, description="照片标签列表")
    is_city_cover: bool = Field(default=False, description="是否设为该城市照片墙封面")

    @field_validator("object_key", "thumb_key")
    @classmethod
    def validate_object_key(cls, value: str) -> str:
        try:
            return validate_media_key_format(value)
        except ValueError as exc:
            raise PydanticCustomError("invalid_object_key", str(exc)) from exc

    @field_validator("title", "caption", "location_name")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned: list[str] = []
        for tag in value:
            t = tag.strip()
            if t and t not in cleaned:
                cleaned.append(t[:20])
        return cleaned


class BatchArchivePhotosRequest(BaseModel):
    """批量存档照片至指定城市照片墙请求体（POST /api/v1/photo-wall/photos）。"""

    province: str = Field(..., min_length=1, max_length=50, description="所属省份")
    city: str = Field(..., min_length=1, max_length=50, description="归属城市")
    auto_light_city: bool = Field(default=True, description="存档时是否自动点亮该城市足迹")
    photos: list[ArchivePhotoInput] = Field(
        ...,
        min_length=1,
        max_length=100,
        description="待存档照片列表（单次最多 50 张）",
    )

    @field_validator("province", "city")
    @classmethod
    def strip_city_fields(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise PydanticCustomError("blank_text", "省市名称不能为空")
        return stripped


class UpdatePhotoWallItemRequest(BaseModel):
    """编辑照片墙单张照片存档请求体（PATCH /api/v1/photo-wall/photos/{photo_id}）。"""

    title: str | None = Field(default=None, max_length=100)
    caption: str | None = Field(default=None, max_length=500)
    location_name: str | None = Field(default=None, max_length=120)
    taken_at: datetime | None = Field(default=None)
    lng: float | None = Field(default=None)
    lat: float | None = Field(default=None)
    coord_type: Literal["gcj02", "wgs84"] = Field(default="gcj02")
    tags: list[str] | None = Field(default=None, max_length=10)

    @field_validator("title", "caption", "location_name")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned: list[str] = []
        for tag in value:
            t = tag.strip()
            if t and t not in cleaned:
                cleaned.append(t[:20])
        return cleaned


class PhotoWallItem(BaseModel):
    """单张城市照片墙存档详情。"""

    id: int
    footprint_id: int | None = None
    province: str
    city: str
    location_name: str | None = None
    title: str | None = None
    caption: str | None = None
    image_url: str | None = None
    thumb_url: str | None = None
    width: int | None = None
    height: int | None = None
    file_size: int | None = None
    mime_type: str = "image/jpeg"
    taken_at: str | None = None
    lng: float | None = None
    lat: float | None = None
    tags: list[str] = Field(default_factory=list)
    is_city_cover: bool = False
    created_at: str | None = None
    updated_at: str | None = None


class BatchArchivePhotosResponse(BaseModel):
    """批量存档照片墙响应载荷。"""

    province: str
    city: str
    footprint_id: int | None = None
    city_auto_lit: bool = False
    archived_count: int
    items: list[PhotoWallItem] = Field(default_factory=list)


class CityPhotoWallGroup(BaseModel):
    """按城市聚合的照片墙封面墙分组。"""

    province: str
    city: str
    footprint_id: int | None = None
    photo_count: int
    cover_photo_id: int | None = None
    cover_thumb_url: str | None = None
    latest_taken_at: str | None = None
    tags: list[str] = Field(default_factory=list)


class CityPhotoWallGroupsResponse(BaseModel):
    """已存档城市照片墙分组总览响应体。"""

    total_cities: int
    total_photos: int
    cities: list[CityPhotoWallGroup] = Field(default_factory=list)


class SetCityCoverResponse(BaseModel):
    """设置城市照片墙封面响应体。"""

    city: str
    cover_photo_id: int
    cover_url: str | None = None


class DeletePhotoWallItemResponse(BaseModel):
    """删除照片墙存档响应体。"""

    deleted_photo_id: int
