"""地理编码、逆地理编码与 POI 搜索 Schema（/api/v1/geo）。"""

from typing import Literal

from pydantic import BaseModel, Field


class RegeoPointInput(BaseModel):
    """单点逆地理编码入参。"""

    client_id: str | None = Field(default=None, max_length=64)
    lng: float = Field(..., description="经度")
    lat: float = Field(..., description="纬度")
    coord_type: Literal["wgs84", "gcj02"] = Field(
        default="wgs84",
        description="输入坐标系（照片 EXIF GPS 默认为 wgs84）",
    )


class BatchRegeoRequest(BaseModel):
    """批量逆地理编码请求体（POST /api/v1/geo/regeo）。"""

    points: list[RegeoPointInput] = Field(..., min_length=1, max_length=50)


class RegeoResultItem(BaseModel):
    """单点逆地理编码结果。"""

    client_id: str | None = None
    lng: float
    lat: float
    province: str
    city: str
    district: str | None = None
    location_name: str | None = None
    formatted_address: str | None = None
    adcode: str | None = None
    source: Literal["amap", "cache", "local"] = "local"


class BatchRegeoResponse(BaseModel):
    """批量逆地理编码响应体。"""

    items: list[RegeoResultItem] = Field(default_factory=list)


class PoiSearchItem(BaseModel):
    """POI 地点搜索结果条目。"""

    poi_id: str
    name: str
    province: str
    city: str
    district: str | None = None
    address: str | None = None
    lng: float
    lat: float
    category: str | None = None


class PoiSearchResponse(BaseModel):
    """POI 搜索响应体（GET /api/v1/geo/poi）。"""

    source: Literal["amap", "local"] = "local"
    items: list[PoiSearchItem] = Field(default_factory=list)
