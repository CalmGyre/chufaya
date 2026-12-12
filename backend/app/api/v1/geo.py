"""地理编码、EXIF 逆地理编码与 POI 搜索路由（/api/v1/geo）。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from redis.asyncio import Redis

from app.api.deps import get_current_user, get_redis_client
from app.core.rate_limit import rate_limit
from app.models.user import User
from app.schemas.common import ApiResponse, success_response
from app.schemas.geo import BatchRegeoRequest, BatchRegeoResponse, PoiSearchResponse
from app.services.geo_service import GeoService

router = APIRouter(prefix="/geo", tags=["Geo"])


def _get_geo_service(redis_client: Annotated[Redis, Depends(get_redis_client)]) -> GeoService:
    return GeoService(redis_client=redis_client)


@router.post(
    "/regeo",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[BatchRegeoResponse],
    summary="批量逆地理编码（将照片 EXIF GPS 坐标精准解析为省/市/景区）",
    dependencies=[Depends(rate_limit(scope="geo_regeo", max_requests=60, window_seconds=60))],
)
async def batch_regeo(
    payload: BatchRegeoRequest,
    request: Request,
    _current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GeoService, Depends(_get_geo_service)],
) -> ApiResponse[BatchRegeoResponse]:
    data = await service.batch_regeo(payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.get(
    "/poi",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[PoiSearchResponse],
    summary="搜索国内景区与地点 POI",
    dependencies=[Depends(rate_limit(scope="geo_poi", max_requests=60, window_seconds=60))],
)
async def search_poi(
    request: Request,
    _current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[GeoService, Depends(_get_geo_service)],
    q: Annotated[str, Query(min_length=1, max_length=60, description="关键词")],
    city: Annotated[str | None, Query(max_length=50, description="限定城市")] = None,
    limit: Annotated[int, Query(ge=1, le=20)] = 10,
) -> ApiResponse[PoiSearchResponse]:
    data = await service.search_poi(keyword=q, city=city, limit=limit)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))
