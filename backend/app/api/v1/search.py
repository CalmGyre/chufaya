"""全局旅行一站式搜索模块（/api/v1/search）：跨城市库、个人足迹、旅程、照片墙与攻略。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_optional_current_user
from app.core.database import get_db
from app.core.storage import storage_client
from app.models.city_footprint import CityFootprint
from app.models.city_photo_wall import CityPhotoWall
from app.models.travel_guide import TravelGuide
from app.models.trip import Trip
from app.models.user import User
from app.schemas.common import ApiResponse, success_response
from app.utils.city_catalog import list_catalog_cities
from app.utils.query import escape_like

router = APIRouter(prefix="/search", tags=["Search"])


class SearchCityHit(BaseModel):
    city: str
    province: str
    intro: str
    matched_hint: str | None = None


class SearchTripHit(BaseModel):
    id: int
    title: str
    status: str
    start_date: str | None = None
    cities: list[str] = Field(default_factory=list)


class SearchPhotoHit(BaseModel):
    id: int
    city: str
    title: str | None = None
    location_name: str | None = None
    thumb_url: str | None = None


class SearchGuideHit(BaseModel):
    id: int
    city: str
    title: str
    summary: str | None = None
    source_type: str


class SearchFootprintHit(BaseModel):
    footprint_id: int
    city: str
    province: str
    footprint_type: str
    note: str | None = None


class GlobalSearchResponse(BaseModel):
    keyword: str
    cities: list[SearchCityHit] = Field(default_factory=list)
    footprints: list[SearchFootprintHit] = Field(default_factory=list)
    trips: list[SearchTripHit] = Field(default_factory=list)
    photos: list[SearchPhotoHit] = Field(default_factory=list)
    guides: list[SearchGuideHit] = Field(default_factory=list)


@router.get(
    "",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[GlobalSearchResponse],
    summary="全局搜索宝藏城市、个人足迹、旅程、照片与攻略",
)
async def global_search(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    q: Annotated[str, Query(min_length=1, max_length=60, description="搜索关键词")],
    limit: Annotated[int, Query(ge=1, le=12)] = 6,
) -> ApiResponse[GlobalSearchResponse]:
    kw = q.strip()
    if not kw:
        return success_response(
            data=GlobalSearchResponse(keyword=""),
            request_id=getattr(request.state, "request_id", None),
        )

    # 1. 搜索内置 36 城宝藏探索库（含景点、美食、别名）
    city_hits: list[SearchCityHit] = []
    for item in list_catalog_cities():
        matched_hint: str | None = None
        if kw in item.city or kw in item.province or any(kw in a for a in item.aliases):
            matched_hint = f"{item.province} · 推荐 {item.recommended_days} 天"
        else:
            spot_hit = next((s.name for s in item.spots if kw in s.name), None)
            food_hit = next((f for f in item.foods if kw in f), None)
            if spot_hit:
                matched_hint = f"景点：{spot_hit}"
            elif food_hit:
                matched_hint = f"美食：{food_hit}"
            elif kw in item.intro:
                matched_hint = item.intro[:24]
        if matched_hint is not None:
            city_hits.append(
                SearchCityHit(
                    city=item.city,
                    province=item.province,
                    intro=item.intro,
                    matched_hint=matched_hint,
                )
            )
            if len(city_hits) >= limit:
                break

    footprint_hits: list[SearchFootprintHit] = []
    trip_hits: list[SearchTripHit] = []
    photo_hits: list[SearchPhotoHit] = []
    guide_hits: list[SearchGuideHit] = []

    if current_user is not None:
        like_pat = f"%{escape_like(kw)}%"

        # 2. 个人足迹 & 心愿单
        fp_stmt = (
            select(CityFootprint)
            .where(
                CityFootprint.user_id == current_user.id,
                CityFootprint.deleted_at.is_(None),
                or_(
                    CityFootprint.city.ilike(like_pat, escape="\\"),
                    CityFootprint.province.ilike(like_pat, escape="\\"),
                    CityFootprint.note.ilike(like_pat, escape="\\"),
                ),
            )
            .order_by(CityFootprint.updated_at.desc())
            .limit(limit)
        )
        for fp in (await db.execute(fp_stmt)).scalars().all():
            footprint_hits.append(
                SearchFootprintHit(
                    footprint_id=fp.id,
                    city=fp.city,
                    province=fp.province,
                    footprint_type="wishlist" if fp.footprint_type == "wishlist" else "visited",
                    note=fp.note,
                )
            )

        # 3. 个人旅程
        trip_stmt = (
            select(Trip)
            .where(
                Trip.user_id == current_user.id,
                Trip.deleted_at.is_(None),
                or_(
                    Trip.title.ilike(like_pat, escape="\\"),
                    Trip.description.ilike(like_pat, escape="\\"),
                ),
            )
            .order_by(Trip.start_date.desc(), Trip.id.desc())
            .limit(limit)
        )
        for t in (await db.execute(trip_stmt)).scalars().all():
            trip_hits.append(
                SearchTripHit(
                    id=t.id,
                    title=t.title,
                    status="completed" if t.status == "completed" else "ongoing",
                    start_date=t.start_date.isoformat() if t.start_date else None,
                    cities=list(t.cities_json or []),
                )
            )

        # 4. 照片墙
        photo_stmt = (
            select(CityPhotoWall)
            .where(
                CityPhotoWall.user_id == current_user.id,
                CityPhotoWall.deleted_at.is_(None),
                or_(
                    CityPhotoWall.city.ilike(like_pat, escape="\\"),
                    CityPhotoWall.title.ilike(like_pat, escape="\\"),
                    CityPhotoWall.location_name.ilike(like_pat, escape="\\"),
                    CityPhotoWall.caption.ilike(like_pat, escape="\\"),
                ),
            )
            .order_by(CityPhotoWall.taken_at.desc(), CityPhotoWall.id.desc())
            .limit(limit)
        )
        for p in (await db.execute(photo_stmt)).scalars().all():
            photo_hits.append(
                SearchPhotoHit(
                    id=p.id,
                    city=p.city,
                    title=p.title,
                    location_name=p.location_name,
                    thumb_url=storage_client.build_public_url(p.thumb_key),
                )
            )

        # 5. 旅游攻略
        guide_stmt = (
            select(TravelGuide)
            .where(
                TravelGuide.user_id == current_user.id,
                TravelGuide.deleted_at.is_(None),
                or_(
                    TravelGuide.title.ilike(like_pat, escape="\\"),
                    TravelGuide.city.ilike(like_pat, escape="\\"),
                    TravelGuide.summary.ilike(like_pat, escape="\\"),
                    TravelGuide.content.ilike(like_pat, escape="\\"),
                ),
            )
            .order_by(TravelGuide.updated_at.desc(), TravelGuide.id.desc())
            .limit(limit)
        )
        for g in (await db.execute(guide_stmt)).scalars().all():
            guide_hits.append(
                SearchGuideHit(
                    id=g.id,
                    city=g.city,
                    title=g.title,
                    summary=g.summary,
                    source_type=g.source_type,
                )
            )

    return success_response(
        data=GlobalSearchResponse(
            keyword=kw,
            cities=city_hits,
            footprints=footprint_hits,
            trips=trip_hits,
            photos=photo_hits,
            guides=guide_hits,
        ),
        request_id=getattr(request.state, "request_id", None),
    )
