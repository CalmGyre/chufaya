"""单次旅程与行程时间轴路由控制器（/api/v1/trips）。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_redis_client
from app.core.database import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, success_response
from app.schemas.guide import GuideDetailItem
from app.schemas.trip import (
    CreateTripNodeRequest,
    CreateTripRequest,
    DeleteTripNodeResponse,
    DeleteTripResponse,
    TripDetailItem,
    TripNodeItem,
    TripStatus,
    TripSummaryItem,
    UpdateTripRequest,
)
from app.services.trip_service import TripService

router = APIRouter(prefix="/trips", tags=["Trips"])


def _get_trip_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
) -> TripService:
    return TripService(db=db, redis_client=redis_client)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[TripSummaryItem],
    summary="创建一次完整旅程",
)
async def create_trip(
    payload: CreateTripRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TripService, Depends(_get_trip_service)],
) -> ApiResponse[TripSummaryItem]:
    data = await service.create_trip(current_user.id, payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[list[TripSummaryItem]],
    summary="获取个人旅程列表",
)
async def list_trips(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TripService, Depends(_get_trip_service)],
    trip_status: Annotated[TripStatus | None, Query(alias="status")] = None,
) -> ApiResponse[list[TripSummaryItem]]:
    data = await service.list_trips(current_user.id, status=trip_status)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.get(
    "/{trip_id}",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[TripDetailItem],
    summary="获取旅程 Day 1 / Day 2 时间轴详情",
)
async def get_trip_detail(
    trip_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TripService, Depends(_get_trip_service)],
) -> ApiResponse[TripDetailItem]:
    data = await service.get_trip_detail(current_user.id, trip_id)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.patch(
    "/{trip_id}",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[TripSummaryItem],
    summary="编辑旅程信息或切换进行中/已结束状态",
)
async def update_trip(
    trip_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    payload: UpdateTripRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TripService, Depends(_get_trip_service)],
) -> ApiResponse[TripSummaryItem]:
    data = await service.update_trip(current_user.id, trip_id, payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.delete(
    "/{trip_id}",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[DeleteTripResponse],
    summary="删除旅程及下属时间轴节点",
)
async def delete_trip(
    trip_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TripService, Depends(_get_trip_service)],
) -> ApiResponse[DeleteTripResponse]:
    data = await service.delete_trip(current_user.id, trip_id)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.post(
    "/{trip_id}/nodes",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[TripNodeItem],
    summary="向旅程时间轴追加打卡节点（可选联动点亮城市）",
)
async def add_trip_node(
    trip_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    payload: CreateTripNodeRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TripService, Depends(_get_trip_service)],
) -> ApiResponse[TripNodeItem]:
    data = await service.add_node(current_user.id, trip_id, payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.delete(
    "/{trip_id}/nodes/{node_id}",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[DeleteTripNodeResponse],
    summary="删除旅程中的单个打卡节点",
)
async def delete_trip_node(
    trip_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    node_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TripService, Depends(_get_trip_service)],
) -> ApiResponse[DeleteTripNodeResponse]:
    data = await service.delete_node(current_user.id, trip_id, node_id)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.post(
    "/{trip_id}/generate-guide",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[GuideDetailItem],
    summary="一键将旅程时间轴与沿途照片整理为旅游攻略草稿",
)
async def generate_guide_from_trip(
    trip_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TripService, Depends(_get_trip_service)],
) -> ApiResponse[GuideDetailItem]:
    data = await service.generate_guide_from_trip(current_user.id, trip_id)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))
