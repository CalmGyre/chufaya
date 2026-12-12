"""足迹地图点亮、想去心愿单、多次重游感想时间轴与旅行勋章 Schema。"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator
from pydantic_core import PydanticCustomError

from app.core.storage import validate_media_key_format


class ThoughtLogItem(BaseModel):
    """单条城市重游/到访感想时间轴记录。"""

    id: str = Field(..., description="感想唯一 ID")
    visited_date: str | None = Field(default=None, description="到访日期（YYYY-MM-DD）")
    companion_type: str | None = Field(default=None, description="同行方式")
    mood: str | None = Field(default=None, description="旅途心情标签")
    content: str = Field(..., description="感想正文")
    created_at: str | None = Field(default=None, description="记录时间")


class AddThoughtRequest(BaseModel):
    """追加城市旅途感想时间轴请求体（POST /api/v1/footprints/cities/{footprint_id}/thoughts）。"""

    visited_date: date | None = Field(default=None, description="本次到访日期（YYYY-MM-DD）")
    companion_type: Literal["solo", "couple", "friends", "family", "group"] | None = Field(
        default=None,
        description="同行方式",
    )
    mood: Literal["happy", "amazed", "relaxed", "foodie", "moved", "healing"] | None = Field(
        default=None,
        description="旅途心情",
    )
    content: str = Field(..., min_length=1, max_length=500, description="旅途感想内容")

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise PydanticCustomError("blank_text", "感想内容不能为空")
        return stripped


class TravelAchievementItem(BaseModel):
    """旅行成就勋章条目。"""

    code: str
    title: str
    icon: str
    description: str
    unlocked: bool
    progress_current: int
    progress_target: int
    tier: Literal["bronze", "silver", "gold", "aurora"] = "bronze"


class LightCityRequest(BaseModel):
    """点亮城市足迹请求体（POST /api/v1/footprints/cities/light）。"""

    province: str = Field(..., min_length=1, max_length=50, description="所属省份，如 四川省")
    city: str = Field(..., min_length=1, max_length=50, description="点亮城市，如 成都市")
    adcode: str | None = Field(default=None, max_length=16, description="行政区划代码")
    lng: float | None = Field(default=None, description="城市经度（默认按 GCJ-02）")
    lat: float | None = Field(default=None, description="城市纬度（默认按 GCJ-02）")
    coord_type: Literal["gcj02", "wgs84"] = Field(
        default="gcj02",
        description="坐标类型，传入 wgs84 时自动纠偏为 GCJ-02",
    )
    visited_date: date | None = Field(default=None, description="到访日期（YYYY-MM-DD）")
    companion_type: Literal["solo", "couple", "friends", "family", "group"] | None = Field(
        default=None,
        description="同行方式",
    )
    mood: Literal["happy", "amazed", "relaxed", "foodie", "moved", "healing"] | None = Field(
        default=None,
        description="旅途心情",
    )
    note: str | None = Field(default=None, max_length=300, description="城市足迹寄语")
    cover_key: str | None = Field(default=None, max_length=255, description="封面图对象存储 Key")

    @field_validator("province", "city")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise PydanticCustomError("blank_text", "省市名称不能为空")
        return stripped

    @field_validator("note", "adcode")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("cover_key")
    @classmethod
    def validate_cover_key(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            return None
        try:
            return validate_media_key_format(stripped)
        except ValueError as exc:
            raise PydanticCustomError("invalid_object_key", str(exc)) from exc


class WishlistCityRequest(BaseModel):
    """加入想去心愿单请求体（POST /api/v1/footprints/wishlist）。"""

    province: str = Field(..., min_length=1, max_length=50, description="所属省份")
    city: str = Field(..., min_length=1, max_length=50, description="目标城市")
    adcode: str | None = Field(default=None, max_length=16, description="行政区划代码")
    lng: float | None = Field(default=None, description="经度（GCJ-02）")
    lat: float | None = Field(default=None, description="纬度（GCJ-02）")
    coord_type: Literal["gcj02", "wgs84"] = Field(default="gcj02")
    note: str | None = Field(default=None, max_length=300, description="种草理由/心愿备注")

    @field_validator("province", "city")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise PydanticCustomError("blank_text", "省市名称不能为空")
        return stripped

    @field_validator("note", "adcode")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class UpdateFootprintRequest(BaseModel):
    """更新已点亮城市足迹请求体（PATCH /api/v1/footprints/cities/{footprint_id}）。"""

    visited_date: date | None = Field(default=None, description="最近到访日期")
    note: str | None = Field(default=None, max_length=300, description="城市足迹寄语")
    cover_key: str | None = Field(default=None, max_length=255, description="封面图对象存储 Key")
    lng: float | None = Field(default=None, description="纠偏后的经度（GCJ-02）")
    lat: float | None = Field(default=None, description="纠偏后的纬度（GCJ-02）")

    @field_validator("note")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("cover_key")
    @classmethod
    def validate_cover_key(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            return None
        try:
            return validate_media_key_format(stripped)
        except ValueError as exc:
            raise PydanticCustomError("invalid_object_key", str(exc)) from exc


class FootprintPreviewPhoto(BaseModel):
    """足迹标点关联的照片预览缩略图。"""

    id: int
    thumb_url: str | None = None
    location_name: str | None = None


class CityFootprintItem(BaseModel):
    """单条城市足迹/心愿单详情。"""

    footprint_id: int
    province: str
    city: str
    adcode: str | None = None
    center_lng: float
    center_lat: float
    visit_count: int
    photo_count: int = 0
    first_visited_date: str | None = None
    last_visited_date: str | None = None
    light_source: str
    footprint_type: Literal["visited", "wishlist"] = "visited"
    note: str | None = None
    thought_logs: list[ThoughtLogItem] = Field(default_factory=list)
    cover_url: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class LightCityResponse(BaseModel):
    """点亮城市足迹响应载荷。"""

    is_newly_lit: bool
    converted_from_wishlist: bool = False
    footprint: CityFootprintItem
    summary: "FootprintSummary"


class WishlistCityResponse(BaseModel):
    """加入心愿单响应载荷。"""

    is_newly_added: bool
    already_visited: bool = False
    item: CityFootprintItem
    wishlist_count: int


class FootprintSummary(BaseModel):
    """用户全国足迹点亮统计摘要。"""

    province_count: int
    city_count: int
    wishlist_count: int = 0
    total_china_provinces: int = 34
    province_coverage_rate: float
    photo_count: int = 0
    years: list[int] = Field(default_factory=list)


class FootprintMarker(BaseModel):
    """全局足迹地图单个城市聚合标点。"""

    footprint_id: int
    province: str
    city: str
    lng: float
    lat: float
    visit_count: int
    photo_count: int = 0
    first_visited_date: str | None = None
    last_visited_date: str | None = None
    footprint_type: Literal["visited", "wishlist"] = "visited"
    cover_thumb_url: str | None = None
    note: str | None = None
    thought_logs: list[ThoughtLogItem] = Field(default_factory=list)
    preview_photos: list[FootprintPreviewPhoto] = Field(default_factory=list)


class GlobalFootprintResponse(BaseModel):
    """全局足迹地图响应体（GET /api/v1/footprints/global）。"""

    summary: FootprintSummary
    markers: list[FootprintMarker] = Field(default_factory=list)
    wishlist_markers: list[FootprintMarker] = Field(default_factory=list)
    achievements: list[TravelAchievementItem] = Field(default_factory=list)


class ProvinceFootprintGroup(BaseModel):
    """按省份聚合的已点亮城市分组。"""

    province: str
    city_count: int
    cities: list[CityFootprintItem] = Field(default_factory=list)


class LitCitiesResponse(BaseModel):
    """已点亮省市列表响应体（GET /api/v1/footprints/cities）。"""

    province_count: int
    city_count: int
    wishlist_count: int = 0
    total_china_provinces: int = 34
    province_coverage_rate: float
    provinces: list[ProvinceFootprintGroup] = Field(default_factory=list)


class AchievementsResponse(BaseModel):
    """旅行成就勋章墙响应体（GET /api/v1/footprints/achievements）。"""

    unlocked_count: int
    total_count: int
    traveler_rank: str
    achievements: list[TravelAchievementItem] = Field(default_factory=list)


class DeleteFootprintResponse(BaseModel):
    """取消点亮城市足迹响应载荷。"""

    deleted_footprint_id: int
