"""城市旅行照片墙存档模块路由控制器（/api/v1/photo-wall）。"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Request, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_redis_client
from app.core.database import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PageData, success_response
from app.schemas.photo_wall import (
    BatchArchivePhotosRequest,
    BatchArchivePhotosResponse,
    CityPhotoWallGroupsResponse,
    DeletePhotoWallItemResponse,
    PhotoWallItem,
    SetCityCoverResponse,
    UpdatePhotoWallItemRequest,
)
from app.services.photo_wall_service import PhotoWallService

router = APIRouter(prefix="/photo-wall", tags=["PhotoWall"])


def _get_photo_wall_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
) -> PhotoWallService:
    return PhotoWallService(db=db, redis_client=redis_client)


@router.post(
    "/photos",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[BatchArchivePhotosResponse],
    summary="单张或批量存档照片至指定城市照片墙",
)
async def archive_photos(
    payload: BatchArchivePhotosRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[PhotoWallService, Depends(_get_photo_wall_service)],
) -> ApiResponse[BatchArchivePhotosResponse]:
    data = await service.archive_photos(current_user.id, payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.get(
    "/cities",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[CityPhotoWallGroupsResponse],
    summary="获取按城市分组的照片墙封面总览",
)
async def list_city_photo_wall_groups(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[PhotoWallService, Depends(_get_photo_wall_service)],
    province: Annotated[str | None, Query(max_length=50, description="按省份筛选")] = None,
    q: Annotated[str | None, Query(max_length=100, description="城市/景点/故事关键词搜索")] = None,
) -> ApiResponse[CityPhotoWallGroupsResponse]:
    data = await service.list_city_groups(current_user.id, province=province, q=q)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.get(
    "/photos",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[PageData[PhotoWallItem]],
    summary="分页查询城市旅行照片墙存档列表",
)
async def list_photo_wall_items(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[PhotoWallService, Depends(_get_photo_wall_service)],
    city: Annotated[str | None, Query(max_length=50, description="按城市筛选")] = None,
    province: Annotated[str | None, Query(max_length=50, description="按省份筛选")] = None,
    tag: Annotated[str | None, Query(max_length=50, description="按标签筛选")] = None,
    q: Annotated[str | None, Query(max_length=100, description="标题/故事/地点关键词")] = None,
    order: Annotated[Literal["desc", "asc"], Query(description="按拍摄时间排序")] = "desc",
    page: Annotated[int, Query(ge=1, le=1000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> ApiResponse[PageData[PhotoWallItem]]:
    data = await service.list_photos(
        current_user.id,
        city=city,
        province=province,
        tag=tag,
        q=q,
        order=order,
        page=page,
        page_size=page_size,
    )
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.get(
    "/photos/{photo_id}",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[PhotoWallItem],
    summary="获取单张照片墙存档详情",
)
async def get_photo_wall_detail(
    photo_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[PhotoWallService, Depends(_get_photo_wall_service)],
) -> ApiResponse[PhotoWallItem]:
    data = await service.get_photo_detail(current_user.id, photo_id)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.patch(
    "/photos/{photo_id}",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[PhotoWallItem],
    summary="编辑城市照片墙存档信息",
)
async def update_photo_wall_item(
    photo_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    payload: UpdatePhotoWallItemRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[PhotoWallService, Depends(_get_photo_wall_service)],
) -> ApiResponse[PhotoWallItem]:
    data = await service.update_photo(current_user.id, photo_id, payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.post(
    "/photos/{photo_id}/set-cover",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[SetCityCoverResponse],
    summary="设为所属城市照片墙封面",
)
async def set_photo_wall_city_cover(
    photo_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[PhotoWallService, Depends(_get_photo_wall_service)],
) -> ApiResponse[SetCityCoverResponse]:
    data = await service.set_city_cover(current_user.id, photo_id)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.delete(
    "/photos/{photo_id}",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[DeletePhotoWallItemResponse],
    summary="删除照片墙存档记录（软删除）",
)
async def delete_photo_wall_item(
    photo_id: Annotated[int, Path(ge=1, le=9223372036854775807)],
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[PhotoWallService, Depends(_get_photo_wall_service)],
) -> ApiResponse[DeletePhotoWallItemResponse]:
    data = await service.delete_photo(current_user.id, photo_id)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))
