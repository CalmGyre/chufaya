"""单次旅程与 Day 1/Day 2 时间轴记忆节点 Schema（/api/v1/trips）。"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator
from pydantic_core import PydanticCustomError

TripStatus = Literal["ongoing", "completed"]
TripCompanionType = Literal["solo", "couple", "friends", "family", "group"]
NodeMoodType = Literal["happy", "amazed", "relaxed", "foodie", "tired", "moved"]


class CreateTripRequest(BaseModel):
    """创建旅程请求体（POST /api/v1/trips）。"""

    title: str = Field(..., min_length=1, max_length=60, description="旅程名称，如：2026 国庆青甘大环线")
    status: TripStatus = Field(default="ongoing", description="进行中或已结束")
    start_date: date | None = Field(default=None, description="出发日期")
    end_date: date | None = Field(default=None, description="返程日期")
    cities: list[str] = Field(default_factory=list, max_length=20, description="途经/目的地城市列表")
    companion_type: TripCompanionType | None = Field(default=None, description="同行方式")
    description: str | None = Field(default=None, max_length=400, description="旅程简介")

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise PydanticCustomError("blank_text", "旅程名称不能为空")
        return stripped

    @field_validator("description")
    @classmethod
    def strip_desc(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("cities")
    @classmethod
    def clean_cities(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for city in value:
            c = city.strip()
            if c and c not in cleaned:
                cleaned.append(c[:50])
        return cleaned


class UpdateTripRequest(BaseModel):
    """编辑旅程请求体（PATCH /api/v1/trips/{trip_id}）。"""

    title: str | None = Field(default=None, min_length=1, max_length=60)
    status: TripStatus | None = Field(default=None)
    start_date: date | None = Field(default=None)
    end_date: date | None = Field(default=None)
    cities: list[str] | None = Field(default=None, max_length=20)
    companion_type: TripCompanionType | None = Field(default=None)
    description: str | None = Field(default=None, max_length=400)

    @field_validator("title")
    @classmethod
    def strip_update_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise PydanticCustomError("blank_text", "旅程名称不能为空")
        return stripped

    @field_validator("cities")
    @classmethod
    def clean_update_cities(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned: list[str] = []
        for city in value:
            c = city.strip()
            if c and c not in cleaned:
                cleaned.append(c[:50])
        return cleaned


class CreateTripNodeRequest(BaseModel):
    """向旅程时间轴添加打卡节点请求体（POST /api/v1/trips/{trip_id}/nodes）。"""

    record_date: date = Field(..., description="发生日期（YYYY-MM-DD）")
    province: str | None = Field(default=None, max_length=50)
    city: str = Field(..., min_length=1, max_length=50)
    location_name: str = Field(..., min_length=1, max_length=120, description="具体打卡景点/地点名")
    content: str | None = Field(default=None, max_length=500, description="节点随记")
    mood: NodeMoodType | None = Field(default=None)
    tags: list[str] | None = Field(default=None, max_length=8)
    lng: float | None = Field(default=None)
    lat: float | None = Field(default=None)
    auto_light_city: bool = Field(default=True, description="记录时是否同步点亮该城市足迹")

    @field_validator("city", "location_name")
    @classmethod
    def strip_required(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise PydanticCustomError("blank_text", "城市和地点名称不能为空")
        return stripped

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
        return cleaned or None


class TripNodeItem(BaseModel):
    """旅程时间轴单个打卡节点。"""

    id: int
    trip_id: int
    record_date: str
    day_index: int
    province: str | None = None
    city: str | None = None
    location_name: str | None = None
    content: str | None = None
    mood: str | None = None
    tags: list[str] = Field(default_factory=list)
    lng: float | None = None
    lat: float | None = None
    created_at: str | None = None


class TripDayGroup(BaseModel):
    """按 Day 1 / Day 2 分组的行程时间轴。"""

    day_index: int
    date: str
    cities: list[str] = Field(default_factory=list)
    nodes: list[TripNodeItem] = Field(default_factory=list)


class TripSummaryItem(BaseModel):
    """旅程列表摘要项。"""

    id: int
    title: str
    status: TripStatus
    start_date: str | None = None
    end_date: str | None = None
    cities: list[str] = Field(default_factory=list)
    companion_type: str | None = None
    description: str | None = None
    node_count: int = 0
    photo_count: int = 0
    created_at: str | None = None
    updated_at: str | None = None


class TripDetailItem(TripSummaryItem):
    """旅程完整时间轴详情。"""

    days: list[TripDayGroup] = Field(default_factory=list)


class DeleteTripResponse(BaseModel):
    """删除旅程响应体。"""

    deleted_trip_id: int


class DeleteTripNodeResponse(BaseModel):
    """删除旅程节点响应体。"""

    deleted_node_id: int
