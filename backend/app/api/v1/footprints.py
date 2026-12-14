"""足迹地图点亮、想去心愿单、感想时间轴与旅行勋章路由控制器（/api/v1/footprints）。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_redis_client
from app.core.database import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, success_response
from app.schemas.footprint import (
    AchievementsResponse,
    AddThoughtRequest,
    CityFootprintItem,
    DeleteFootprintResponse,
    GlobalFootprintResponse,
    LightCityRequest,
    LightCityResponse,
    LitCitiesResponse,
    UpdateFootprintRequest,
    WishlistCityRequest,
    WishlistCityResponse,
)
from app.services.footprint_service import FootprintService

router = APIRouter(prefix="/footprints", tags=["Footprints"])


def _get_footprint_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
) -> FootprintService:
    return FootprintService(db=db, redis_client=redis_client)


@router.post(
    "/cities/light",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[LightCityResponse],
    summary="点亮城市足迹（首次创建/心愿单转正/重复打卡累加）",
)
async def light_city(
    payload: LightCityRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FootprintService, Depends(_get_footprint_service)],
) -> ApiResponse[LightCityResponse]:
    data = await service.light_city(current_user.id, payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.post(
    "/wishlist",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[WishlistCityResponse],
    summary="将城市加入想去心愿单",
)
async def add_wishlist_city(
    payload: WishlistCityRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FootprintService, Depends(_get_footprint_service)],
) -> ApiResponse[WishlistCityResponse]:
    data = await service.add_wishlist_city(current_user.id, payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.get(
    "/wishlist",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[list[CityFootprintItem]],
    summary="获取想去心愿单城市列表",
)
async def list_wishlist_cities(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FootprintService, Depends(_get_footprint_service)],
) -> ApiResponse[list[CityFootprintItem]]:
    data = await service.list_wishlist_cities(current_user.id)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.delete(
    "/wishlist/{footprint_id}",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[DeleteFootprintResponse],
    summary="移出想去心愿单",
)
async def remove_wishlist_city(
    footprint_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FootprintService, Depends(_get_footprint_service)],
) -> ApiResponse[DeleteFootprintResponse]:
    data = await service.delete_footprint(current_user.id, footprint_id, expected_type="wishlist")
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.get(
    "/achievements",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[AchievementsResponse],
    summary="获取个人旅行成就勋章墙与旅人称号",
)
async def get_achievements(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FootprintService, Depends(_get_footprint_service)],
) -> ApiResponse[AchievementsResponse]:
    data = await service.get_achievements(current_user.id)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.get(
    "/cities",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[LitCitiesResponse],
    summary="获取按省份分组的已点亮城市列表与全国点亮进度",
)
async def list_lit_cities(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FootprintService, Depends(_get_footprint_service)],
) -> ApiResponse[LitCitiesResponse]:
    data = await service.list_lit_cities(current_user.id)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.get(
    "/global",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[GlobalFootprintResponse],
    summary="获取全局国内足迹地图标点、心愿单星点与成就统计",
)
async def get_global_footprints(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FootprintService, Depends(_get_footprint_service)],
    province: Annotated[str | None, Query(max_length=50, description="按省份筛选")] = None,
    city: Annotated[str | None, Query(max_length=50, description="按城市筛选")] = None,
    bbox: Annotated[
        str | None,
        Query(max_length=100, description="地图可视区域范围 min_lng,min_lat,max_lng,max_lat"),
    ] = None,
    year: Annotated[int | None, Query(ge=1990, le=2100, description="按到访年份筛选")] = None,
) -> ApiResponse[GlobalFootprintResponse]:
    data = await service.get_global_footprints(
        current_user.id,
        province=province,
        city=city,
        bbox=bbox,
        year=year,
    )
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.post(
    "/cities/{footprint_id}/thoughts",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[CityFootprintItem],
    summary="为城市足迹追加一条旅途感想时间轴记录",
)
async def add_thought_entry(
    footprint_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    payload: AddThoughtRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FootprintService, Depends(_get_footprint_service)],
) -> ApiResponse[CityFootprintItem]:
    data = await service.add_thought_entry(current_user.id, footprint_id, payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.delete(
    "/cities/{footprint_id}/thoughts/{thought_id}",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[CityFootprintItem],
    summary="删除单条城市旅途感想记录",
)
async def delete_thought_entry(
    footprint_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    thought_id: Annotated[str, Path(min_length=1, max_length=64)],
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FootprintService, Depends(_get_footprint_service)],
) -> ApiResponse[CityFootprintItem]:
    data = await service.delete_thought_entry(current_user.id, footprint_id, thought_id)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.patch(
    "/cities/{footprint_id}",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[CityFootprintItem],
    summary="编辑已点亮城市足迹信息",
)
async def update_footprint(
    footprint_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    payload: UpdateFootprintRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FootprintService, Depends(_get_footprint_service)],
) -> ApiResponse[CityFootprintItem]:
    data = await service.update_footprint(current_user.id, footprint_id, payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.delete(
    "/cities/{footprint_id}",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[DeleteFootprintResponse],
    summary="取消点亮城市足迹（软删除）",
)
async def delete_footprint(
    footprint_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[FootprintService, Depends(_get_footprint_service)],
) -> ApiResponse[DeleteFootprintResponse]:
    data = await service.delete_footprint(current_user.id, footprint_id)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))
