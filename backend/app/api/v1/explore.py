"""城市探索与天气智能推荐模块路由控制器（/api/v1/explore，支持游客免登录浏览）。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_optional_current_user, get_redis_client
from app.core.database import get_db
from app.core.rate_limit import rate_limit
from app.models.user import User
from app.schemas.common import ApiResponse, success_response
from app.schemas.explore import (
    CityWeatherInfo,
    ExploreCityDetailResponse,
    ExploreCityListResponse,
    ExplorePreference,
    SeasonType,
    SmartRecommendationResponse,
    TripScopeType,
    WeatherWindowType,
)
from app.services.explore_service import ExploreService

router = APIRouter(prefix="/explore", tags=["Explore"])


def _get_explore_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
) -> ExploreService:
    return ExploreService(db=db, redis_client=redis_client)


@router.get(
    "/cities",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[ExploreCityListResponse],
    summary="获取国内城市探索列表（游客免登录可逛，登录自动融合足迹与心愿单）",
)
async def list_explore_cities(
    request: Request,
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    service: Annotated[ExploreService, Depends(_get_explore_service)],
    province: Annotated[str | None, Query(max_length=50, description="按省份筛选")] = None,
    tag: Annotated[ExplorePreference | None, Query(description="按特色标签筛选")] = None,
    season: Annotated[SeasonType | None, Query(description="按最佳季节筛选")] = None,
    q: Annotated[str | None, Query(max_length=100, description="城市/美食/简介关键词")] = None,
    only_unvisited: Annotated[bool, Query(description="是否仅展示尚未点亮的城市")] = False,
    only_wishlist: Annotated[bool, Query(description="是否仅展示心愿单城市")] = False,
    origin_city: Annotated[str | None, Query(max_length=50, description="出发城市（计算交通距离）")] = None,
) -> ApiResponse[ExploreCityListResponse]:
    data = await service.list_explore_cities(
        current_user.id if current_user else None,
        province=province,
        tag=tag,
        season=season,
        q=q,
        only_unvisited=only_unvisited,
        only_wishlist=only_wishlist,
        origin_city=origin_city,
    )
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.get(
    "/cities/{city}",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[ExploreCityDetailResponse],
    summary="获取单个城市探索聚合详情（游客免登录可逛）",
)
async def get_explore_city_detail(
    city: Annotated[str, Path(min_length=1, max_length=50)],
    request: Request,
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    service: Annotated[ExploreService, Depends(_get_explore_service)],
) -> ApiResponse[ExploreCityDetailResponse]:
    data = await service.get_city_detail(current_user.id if current_user else None, city)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.get(
    "/weather",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[CityWeatherInfo],
    summary="查询国内城市实时天气、预报与出行指数",
    dependencies=[Depends(rate_limit(scope="explore_weather", max_requests=60, window_seconds=60))],
)
async def get_city_weather(
    request: Request,
    service: Annotated[ExploreService, Depends(_get_explore_service)],
    city: Annotated[str, Query(min_length=1, max_length=50, description="城市名称，如 成都市 或 成都")],
    force_refresh: Annotated[bool, Query(description="是否跳过缓存强制刷新实时天气")] = False,
) -> ApiResponse[CityWeatherInfo]:
    data = await service.get_city_weather(city, force_refresh=force_refresh)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.get(
    "/recommendations",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[SmartRecommendationResponse],
    summary="基于实时/未来3天天气与出发地距离的智能游玩/城市推荐",
    dependencies=[Depends(rate_limit(scope="explore_rec", max_requests=60, window_seconds=60))],
)
async def get_weather_recommendations(
    request: Request,
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    service: Annotated[ExploreService, Depends(_get_explore_service)],
    city: Annotated[str | None, Query(max_length=50)] = None,
    preference: Annotated[ExplorePreference | None, Query()] = None,
    exclude_visited: Annotated[bool, Query()] = False,
    origin_city: Annotated[str | None, Query(max_length=50, description="出发城市")] = None,
    trip_scope: Annotated[TripScopeType | None, Query(description="行程跨度：weekend/short/long")] = None,
    window: Annotated[WeatherWindowType, Query(description="天气窗口：now/weekend")] = "now",
    limit: Annotated[int, Query(ge=1, le=20)] = 6,
) -> ApiResponse[SmartRecommendationResponse]:
    data = await service.get_smart_recommendations(
        current_user.id if current_user else None,
        city=city,
        preference=preference,
        exclude_visited=exclude_visited,
        origin_city=origin_city,
        trip_scope=trip_scope,
        window=window,
        limit=limit,
    )
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))
