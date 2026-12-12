"""城市探索与天气智能推荐模块请求与响应 Schema。"""

from typing import Literal

from pydantic import BaseModel, Field

SeasonType = Literal["spring", "summer", "autumn", "winter"]
ExplorePreference = Literal["scenery", "food", "culture", "indoor", "relax", "nightlife"]
TripScopeType = Literal["weekend", "short", "long"]
WeatherWindowType = Literal["now", "weekend"]


class WeatherForecastDay(BaseModel):
    """未来单日天气预报。"""

    date: str
    day_weather: str
    night_weather: str
    temp_min_c: int
    temp_max_c: int


class CityWeatherInfo(BaseModel):
    """城市实时天气与出行指数。"""

    province: str
    city: str
    adcode: str
    weather: str
    weather_category: str  # sunny | cloudy | rainy | snowy | windy
    temperature_c: int
    humidity: int
    wind_direction: str
    wind_power: str
    comfort_level: str
    travel_suitability_score: int = Field(ge=0, le=100)
    umbrella_needed: bool
    outdoor_suitable: bool
    dressing_advice: str
    packing_checklist: list[str] = Field(default_factory=list)
    data_source: str  # amap | cache | fallback
    report_time: str
    forecast: list[WeatherForecastDay] = Field(default_factory=list)


class ExploreSpotItem(BaseModel):
    """城市探索景点/推荐点位。"""

    name: str
    category: str
    indoor: bool
    duration_hours: float
    description: str
    tip: str
    match_score: int | None = None
    recommend_reason: str | None = None


class ExploreCityCard(BaseModel):
    """城市探索列表卡片。"""

    province: str
    city: str
    adcode: str
    center_lng: float
    center_lat: float
    intro: str
    best_seasons: list[str] = Field(default_factory=list)
    recommended_days: int
    tags: list[str] = Field(default_factory=list)
    foods: list[str] = Field(default_factory=list)
    is_lit: bool = False
    is_wishlist: bool = False
    visit_count: int = 0
    photo_count: int = 0
    distance_km: float | None = None
    travel_time_hint: str | None = None


class ExploreCityListResponse(BaseModel):
    """城市探索列表响应体（GET /api/v1/explore/cities）。"""

    total: int
    items: list[ExploreCityCard] = Field(default_factory=list)


class ExploreCityDetailResponse(BaseModel):
    """单个城市探索聚合详情（GET /api/v1/explore/cities/{city}）。"""

    city_info: ExploreCityCard
    guide_count: int = 0
    weather: CityWeatherInfo
    spots: list[ExploreSpotItem] = Field(default_factory=list)
    travel_tips: list[str] = Field(default_factory=list)


class WeatherCityRecommendation(BaseModel):
    """全国天气智能推荐城市条目。"""

    province: str
    city: str
    adcode: str
    center_lng: float = 0.0
    center_lat: float = 0.0
    match_score: int = Field(ge=0, le=100)
    is_lit: bool = False
    is_wishlist: bool = False
    wishlist_good_weather: bool = False
    recommended_days: int
    distance_km: float | None = None
    travel_time_hint: str | None = None
    tags: list[str] = Field(default_factory=list)
    recommend_reasons: list[str] = Field(default_factory=list)
    weather: CityWeatherInfo
    top_spots: list[ExploreSpotItem] = Field(default_factory=list)


class SmartRecommendationResponse(BaseModel):
    """天气智能推荐统一响应体（GET /api/v1/explore/recommendations）。"""

    mode: Literal["city", "national"]
    preference: str | None = None
    origin_city: str | None = None
    trip_scope: TripScopeType | None = None
    window: WeatherWindowType = "now"
    # 单城模式字段
    city: str | None = None
    province: str | None = None
    weather: CityWeatherInfo | None = None
    recommended_spots: list[ExploreSpotItem] = Field(default_factory=list)
    recommended_foods: list[str] = Field(default_factory=list)
    travel_tips: list[str] = Field(default_factory=list)
    packing_checklist: list[str] = Field(default_factory=list)
    # 全国城市榜模式字段
    recommended_cities: list[WeatherCityRecommendation] = Field(default_factory=list)
