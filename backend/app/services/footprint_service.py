"""足迹地图点亮、想去心愿单、多次重游感想时间轴与旅行勋章服务层。"""

import logging
import uuid
from collections import defaultdict
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException, ErrorCode
from app.core.storage import assert_user_owned_media_key, storage_client
from app.models.city_footprint import CityFootprint
from app.models.city_photo_wall import CityPhotoWall
from app.models.travel_guide import TravelGuide
from app.schemas.common import CN_TIMEZONE, format_cn_datetime
from app.schemas.footprint import (
    AchievementsResponse,
    AddThoughtRequest,
    CityFootprintItem,
    DeleteFootprintResponse,
    FootprintMarker,
    FootprintPreviewPhoto,
    FootprintSummary,
    GlobalFootprintResponse,
    LightCityRequest,
    LightCityResponse,
    LitCitiesResponse,
    ProvinceFootprintGroup,
    ThoughtLogItem,
    TravelAchievementItem,
    UpdateFootprintRequest,
    WishlistCityRequest,
    WishlistCityResponse,
)
from app.utils.city_catalog import find_city_in_catalog
from app.utils.coord import wgs84_to_gcj02

logger = logging.getLogger(__name__)
TOTAL_CHINA_PROVINCES = 34
MAX_THOUGHT_LOGS_PER_CITY = 50


def _utcnow_naive() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _today_cn() -> date:
    return datetime.now(CN_TIMEZONE).date()


def validate_china_coords(lng: float, lat: float, coord_type: str = "gcj02") -> tuple[float, float]:
    """校验国内经纬度合法性并在需要时执行 WGS-84 -> GCJ-02 纠偏。"""
    if not (73.0 <= lng <= 136.0 and 3.0 <= lat <= 54.0):
        raise AppException(
            code=ErrorCode.INVALID_COORDINATES,
            message="坐标超出国内有效范围或经纬度非法",
            http_status=400,
        )
    if coord_type == "wgs84":
        return wgs84_to_gcj02(lng, lat)
    return round(lng, 7), round(lat, 7)


def _parse_bbox(bbox: str) -> tuple[float, float, float, float]:
    parts = [p.strip() for p in bbox.split(",")]
    if len(parts) != 4:
        raise AppException(
            code=ErrorCode.INVALID_COORDINATES,
            message="bbox 参数格式非法，应为 min_lng,min_lat,max_lng,max_lat",
            http_status=400,
        )
    try:
        min_lng, min_lat, max_lng, max_lat = (float(p) for p in parts)
    except ValueError as exc:
        raise AppException(
            code=ErrorCode.INVALID_COORDINATES,
            message="bbox 参数必须为合法经纬度数值",
            http_status=400,
        ) from exc

    if min_lng > max_lng or min_lat > max_lat:
        raise AppException(
            code=ErrorCode.INVALID_COORDINATES,
            message="bbox 范围非法，最小值不能大于最大值",
            http_status=400,
        )
    if not (
        73.0 <= min_lng <= 136.0
        and 73.0 <= max_lng <= 136.0
        and 3.0 <= min_lat <= 54.0
        and 3.0 <= max_lat <= 54.0
    ):
        raise AppException(
            code=ErrorCode.INVALID_COORDINATES,
            message="bbox 坐标超出国内有效范围",
            http_status=400,
        )
    return min_lng, min_lat, max_lng, max_lat


def _serialize_thought_logs(fp: CityFootprint) -> list[ThoughtLogItem]:
    """将数据库 thought_logs_json 与历史单条 note 统一归一化为时间轴条目。"""
    raw_logs = list(fp.thought_logs_json or [])
    items: list[ThoughtLogItem] = []
    for idx, entry in enumerate(raw_logs):
        if not isinstance(entry, dict):
            continue
        content = str(entry.get("content") or "").strip()
        if not content:
            continue
        items.append(
            ThoughtLogItem(
                id=str(entry.get("id") or f"legacy_{fp.id}_{idx}"),
                visited_date=entry.get("visited_date"),
                companion_type=entry.get("companion_type"),
                mood=entry.get("mood"),
                content=content,
                created_at=entry.get("created_at"),
            )
        )
    # 兼容旧数据：若仅有 note 而无 thought_logs_json，自动映射为 1 条初始感想
    if not items and fp.note and fp.note.strip():
        items.append(
            ThoughtLogItem(
                id=f"note_{fp.id}",
                visited_date=fp.last_visited_date.isoformat() if fp.last_visited_date else None,
                companion_type=None,
                mood=None,
                content=fp.note.strip(),
                created_at=format_cn_datetime(fp.updated_at or fp.created_at),
            )
        )
    return items


def _append_thought_log(
    existing_logs: list[dict[str, Any]] | None,
    *,
    content: str,
    visited_date: date | None,
    companion_type: str | None = None,
    mood: str | None = None,
) -> list[dict[str, Any]]:
    logs = [dict(item) for item in (existing_logs or []) if isinstance(item, dict)]
    new_entry = {
        "id": f"th_{uuid.uuid4().hex[:10]}",
        "visited_date": visited_date.isoformat() if visited_date else _today_cn().isoformat(),
        "companion_type": companion_type,
        "mood": mood,
        "content": content.strip(),
        "created_at": format_cn_datetime(_utcnow_naive()),
    }
    logs.insert(0, new_entry)
    return logs[:MAX_THOUGHT_LOGS_PER_CITY]


def _normalize_prov_key(province: str) -> str:
    return (
        province.replace("壮族自治区", "")
        .replace("回族自治区", "")
        .replace("维吾尔自治区", "")
        .replace("特别行政区", "")
        .replace("自治区", "")
        .replace("省", "")
        .replace("市", "")
        .strip()
    )


def _normalize_city_key(city: str) -> str:
    return city.replace("市", "").replace("地区", "").replace("盟", "").strip()


def compute_travel_achievements(
    visited_footprints: list[CityFootprint],
    *,
    photo_count: int = 0,
    guide_count: int = 0,
) -> tuple[list[TravelAchievementItem], str]:
    """根据用户已点亮足迹、照片与攻略数据计算 10 枚趣味旅行成就勋章与旅人称号。"""
    prov_keys = {_normalize_prov_key(fp.province) for fp in visited_footprints}
    city_keys = {_normalize_city_key(fp.city) for fp in visited_footprints}
    city_count = len(visited_footprints)
    prov_count = len(prov_keys)
    revisit_max = max((fp.visit_count for fp in visited_footprints), default=0)

    municipalities = {"北京", "天津", "上海", "重庆"}
    mun_hit = len(prov_keys & municipalities)

    jiangnan_cities = {"杭州", "苏州", "南京", "扬州", "无锡", "绍兴", "宁波", "嘉兴", "上海"}
    jiangnan_hit = len(city_keys & jiangnan_cities)

    sichuan_cq_cities = {"成都", "重庆", "乐山", "绵阳", "宜宾", "自贡", "甘孜", "阿坝", "凉山"}
    sc_hit = len(city_keys & sichuan_cq_cities)

    coastal_cities = {
        "三亚",
        "厦门",
        "青岛",
        "大连",
        "威海",
        "珠海",
        "深圳",
        "海口",
        "泉州",
        "汕头",
        "平潭",
        "烟台",
        "舟山",
        "北海",
        "湛江",
    }
    coastal_hit = len(city_keys & coastal_cities)

    northwest_provs = {"新疆", "青海", "甘肃", "宁夏", "西藏", "内蒙古"}
    nw_hit = len(prov_keys & northwest_provs)

    east_west_crossed = (
        any(float(fp.lng) < 103.0 for fp in visited_footprints)
        and any(float(fp.lng) > 116.0 for fp in visited_footprints)
    )
    north_south_crossed = (
        any(float(fp.lat) < 25.0 for fp in visited_footprints)
        and any(float(fp.lat) > 39.0 for fp in visited_footprints)
    )

    achievements = [
        TravelAchievementItem(
            code="first_step",
            title="出发鸭初航",
            icon="🐥",
            description="点亮人生第 1 座中国城市足迹",
            unlocked=city_count >= 1,
            progress_current=min(city_count, 1),
            progress_target=1,
            tier="bronze",
        ),
        TravelAchievementItem(
            code="five_cities",
            title="山河漫游者",
            icon="🧭",
            description="累计点亮 5 座国内城市",
            unlocked=city_count >= 5,
            progress_current=min(city_count, 5),
            progress_target=5,
            tier="silver",
        ),
        TravelAchievementItem(
            code="fifteen_cities",
            title="星图探索家",
            icon="✨",
            description="累计点亮 15 座国内城市",
            unlocked=city_count >= 15,
            progress_current=min(city_count, 15),
            progress_target=15,
            tier="gold",
        ),
        TravelAchievementItem(
            code="ten_provinces",
            title="踏遍十省山河",
            icon="🗺",
            description="足迹覆盖 10 个及以上省级行政区",
            unlocked=prov_count >= 10,
            progress_current=min(prov_count, 10),
            progress_target=10,
            tier="aurora",
        ),
        TravelAchievementItem(
            code="four_municipalities",
            title="四大直辖市满贯",
            icon="🏙",
            description="集齐北京、上海、天津、重庆四大直辖市",
            unlocked=mun_hit >= 4,
            progress_current=mun_hit,
            progress_target=4,
            tier="gold",
        ),
        TravelAchievementItem(
            code="jiangnan_poetry",
            title="江南烟雨客",
            icon="🪷",
            description="打卡 3 座及以上江南名城（杭/苏/宁/扬/沪等）",
            unlocked=jiangnan_hit >= 3,
            progress_current=min(jiangnan_hit, 3),
            progress_target=3,
            tier="silver",
        ),
        TravelAchievementItem(
            code="spicy_soul",
            title="巴蜀烟火胃",
            icon="🌶",
            description="打卡成都与重庆等 2 座及以上川渝城市",
            unlocked=sc_hit >= 2,
            progress_current=min(sc_hit, 2),
            progress_target=2,
            tier="bronze",
        ),
        TravelAchievementItem(
            code="sea_breeze",
            title="逐浪看海人",
            icon="🌊",
            description="打卡 3 座及以上宝藏海滨城市",
            unlocked=coastal_hit >= 3,
            progress_current=min(coastal_hit, 3),
            progress_target=3,
            tier="silver",
        ),
        TravelAchievementItem(
            code="hu_line_crosser",
            title="跨越山海经纬",
            icon="🏔",
            description="同时拥有西部（<103°E）与东部（>116°E）或南北跨越足迹",
            unlocked=east_west_crossed or north_south_crossed or nw_hit >= 2,
            progress_current=1 if (east_west_crossed or north_south_crossed or nw_hit >= 2) else 0,
            progress_target=1,
            tier="aurora",
        ),
        TravelAchievementItem(
            code="story_keeper",
            title="旅途记忆收藏家",
            icon="📸",
            description="累计存档 10 张照片或创作 2 篇旅行攻略，或重游同一城 ≥ 2 次",
            unlocked=photo_count >= 10 or guide_count >= 2 or revisit_max >= 2,
            progress_current=min(photo_count, 10),
            progress_target=10,
            tier="gold",
        ),
    ]

    unlocked = sum(1 for a in achievements if a.unlocked)
    if city_count >= 20 or unlocked >= 8:
        rank = "星河首席大玩家"
    elif city_count >= 10 or unlocked >= 5:
        rank = "山海资深探索官"
    elif city_count >= 4 or unlocked >= 3:
        rank = "自由行进阶旅人"
    elif city_count >= 1:
        rank = "新锐出发鸭旅人"
    else:
        rank = "整装待发的旅行家"
    return achievements, rank


class FootprintService:
    """足迹地图点亮、想去心愿单、多次重游感想时间轴与统计服务。"""

    def __init__(self, db: AsyncSession, redis_client: Redis | None = None) -> None:
        self.db = db
        self.redis = redis_client

    async def _invalidate_user_cache(self, user_id: int) -> None:
        if self.redis is None:
            return
        try:
            await self.redis.delete(f"user:stats:{user_id}")
        except Exception as exc:  # noqa: BLE001
            logger.debug("Failed to invalidate user stats cache: %s", exc)

    async def _load_city_photo_stats(
        self,
        user_id: int,
    ) -> tuple[dict[str, int], dict[str, list[CityPhotoWall]]]:
        """按城市聚合用户照片墙存档数及前 3 张预览照。"""
        stmt = (
            select(CityPhotoWall)
            .where(CityPhotoWall.user_id == user_id, CityPhotoWall.deleted_at.is_(None))
            .order_by(
                CityPhotoWall.is_city_cover.desc(),
                CityPhotoWall.taken_at.desc(),
                CityPhotoWall.id.desc(),
            )
        )
        photos = list((await self.db.execute(stmt)).scalars().all())
        counts: dict[str, int] = defaultdict(int)
        previews: dict[str, list[CityPhotoWall]] = defaultdict(list)
        for photo in photos:
            counts[photo.city] += 1
            if len(previews[photo.city]) < 3:
                previews[photo.city].append(photo)
        return counts, previews

    def _to_city_item(self, fp: CityFootprint, photo_count: int) -> CityFootprintItem:
        fp_type = "wishlist" if fp.footprint_type == "wishlist" else "visited"
        return CityFootprintItem(
            footprint_id=fp.id,
            province=fp.province,
            city=fp.city,
            adcode=fp.adcode,
            center_lng=float(fp.lng),
            center_lat=float(fp.lat),
            visit_count=fp.visit_count,
            photo_count=photo_count,
            first_visited_date=fp.first_visited_date.isoformat() if fp.first_visited_date else None,
            last_visited_date=fp.last_visited_date.isoformat() if fp.last_visited_date else None,
            light_source=fp.light_source,
            footprint_type=fp_type,
            note=fp.note,
            thought_logs=_serialize_thought_logs(fp),
            cover_url=storage_client.build_public_url(fp.cover_key),
            created_at=format_cn_datetime(fp.created_at),
            updated_at=format_cn_datetime(fp.updated_at),
        )

    def _to_marker(
        self,
        fp: CityFootprint,
        counts: dict[str, int],
        previews: dict[str, list[CityPhotoWall]],
    ) -> FootprintMarker:
        city_previews = previews.get(fp.city, [])
        cover_key = fp.cover_key or (city_previews[0].thumb_key if city_previews else None)
        fp_type = "wishlist" if fp.footprint_type == "wishlist" else "visited"
        return FootprintMarker(
            footprint_id=fp.id,
            province=fp.province,
            city=fp.city,
            lng=float(fp.lng),
            lat=float(fp.lat),
            visit_count=fp.visit_count,
            photo_count=counts.get(fp.city, 0),
            first_visited_date=fp.first_visited_date.isoformat() if fp.first_visited_date else None,
            last_visited_date=fp.last_visited_date.isoformat() if fp.last_visited_date else None,
            footprint_type=fp_type,
            cover_thumb_url=storage_client.build_public_url(cover_key),
            note=fp.note,
            thought_logs=_serialize_thought_logs(fp),
            preview_photos=[
                FootprintPreviewPhoto(
                    id=p.id,
                    thumb_url=storage_client.build_public_url(p.thumb_key),
                    location_name=p.location_name,
                )
                for p in city_previews
            ],
        )

    async def _build_summary(self, user_id: int) -> FootprintSummary:
        stmt = select(
            CityFootprint.province,
            CityFootprint.city,
            CityFootprint.footprint_type,
            CityFootprint.first_visited_date,
            CityFootprint.last_visited_date,
        ).where(
            CityFootprint.user_id == user_id,
            CityFootprint.deleted_at.is_(None),
        )
        rows = (await self.db.execute(stmt)).all()
        provinces: set[str] = set()
        cities: set[str] = set()
        wishlist_count = 0
        years: set[int] = set()

        for prov, city, fp_type, first_d, last_d in rows:
            if fp_type == "wishlist":
                wishlist_count += 1
                continue
            provinces.add(prov)
            cities.add(city)
            if first_d:
                years.add(first_d.year)
            if last_d:
                years.add(last_d.year)

        photo_count_stmt = select(func.count(CityPhotoWall.id)).where(
            CityPhotoWall.user_id == user_id,
            CityPhotoWall.deleted_at.is_(None),
        )
        photo_count = int((await self.db.execute(photo_count_stmt)).scalar_one() or 0)
        coverage = round(min(1.0, len(provinces) / TOTAL_CHINA_PROVINCES), 4)
        return FootprintSummary(
            province_count=len(provinces),
            city_count=len(cities),
            wishlist_count=wishlist_count,
            total_china_provinces=TOTAL_CHINA_PROVINCES,
            province_coverage_rate=coverage,
            photo_count=photo_count,
            years=sorted(years, reverse=True),
        )

    async def ensure_city_lit(
        self,
        *,
        user_id: int,
        province: str,
        city: str,
        lng: float | None = None,
        lat: float | None = None,
        coord_type: str = "gcj02",
        visited_date: date | None = None,
        light_source: str = "manual",
        note: str | None = None,
        companion_type: str | None = None,
        mood: str | None = None,
        cover_key: str | None = None,
        adcode: str | None = None,
        increment_visit_if_exists: bool = True,
    ) -> tuple[CityFootprint, bool]:
        """点亮或更新城市足迹（支持从照片墙/旅程复用，心愿单自动转正），返回 (CityFootprint, is_newly_lit)。"""
        cover_key = assert_user_owned_media_key(user_id, cover_key)
        clean_city = city.strip()
        catalog = find_city_in_catalog(clean_city)
        resolved_city = catalog.city if catalog and clean_city in catalog.aliases else clean_city
        resolved_province = (catalog.province if catalog else province.strip()) or province.strip()
        resolved_adcode = adcode or (catalog.adcode if catalog else None)

        if lng is not None or lat is not None:
            if lng is None or lat is None:
                raise AppException(
                    code=ErrorCode.INVALID_COORDINATES,
                    message="经度与纬度必须成对提供",
                    http_status=400,
                )
            resolved_lng, resolved_lat = validate_china_coords(lng, lat, coord_type)
        elif catalog is not None:
            resolved_lng, resolved_lat = catalog.lng, catalog.lat
        else:
            raise AppException(
                code=ErrorCode.INVALID_COORDINATES,
                message="该城市未内置默认中心坐标，请传入有效的国内经纬度（lng/lat）",
                http_status=400,
            )

        target_date = visited_date or _today_cn()

        stmt = (
            select(CityFootprint)
            .where(CityFootprint.user_id == user_id, CityFootprint.city == resolved_city)
            .order_by(CityFootprint.id.desc())
            .limit(1)
        )
        existing = (await self.db.execute(stmt)).scalar_one_or_none()

        if existing is None:
            thought_logs = (
                _append_thought_log(
                    None,
                    content=note,
                    visited_date=target_date,
                    companion_type=companion_type,
                    mood=mood,
                )
                if note
                else None
            )
            fp = CityFootprint(
                user_id=user_id,
                province=resolved_province,
                city=resolved_city,
                adcode=resolved_adcode,
                lng=Decimal(str(resolved_lng)),
                lat=Decimal(str(resolved_lat)),
                first_visited_date=target_date,
                last_visited_date=target_date,
                visit_count=1,
                light_source=light_source,
                footprint_type="visited",
                note=note,
                thought_logs_json=thought_logs,
                cover_key=cover_key,
            )
            self.db.add(fp)
            await self.db.flush()
            return fp, True

        if existing.deleted_at is not None or existing.footprint_type == "wishlist":
            # 曾取消点亮或从「想去心愿单」转正为已点亮
            was_deleted = existing.deleted_at is not None
            existing.deleted_at = None
            existing.footprint_type = "visited"
            existing.province = resolved_province
            existing.adcode = resolved_adcode or existing.adcode
            existing.lng = Decimal(str(resolved_lng))
            existing.lat = Decimal(str(resolved_lat))
            existing.first_visited_date = target_date
            existing.last_visited_date = target_date
            existing.visit_count = 1
            existing.light_source = light_source
            if was_deleted:
                existing.note = None
                existing.thought_logs_json = None
                existing.cover_key = None
            if note is not None:
                existing.note = note
                existing.thought_logs_json = _append_thought_log(
                    None if was_deleted else existing.thought_logs_json,
                    content=note,
                    visited_date=target_date,
                    companion_type=companion_type,
                    mood=mood,
                )
            if cover_key is not None:
                existing.cover_key = cover_key
            await self.db.flush()
            return existing, True

        # 已点亮城市再次打卡/归档：更新统计与时间跨度，感想追加到时间轴不覆盖历史
        if increment_visit_if_exists:
            existing.visit_count += 1
        if existing.first_visited_date is None or target_date < existing.first_visited_date:
            existing.first_visited_date = target_date
        if existing.last_visited_date is None or target_date > existing.last_visited_date:
            existing.last_visited_date = target_date
        if note is not None:
            existing.note = note
            existing.thought_logs_json = _append_thought_log(
                existing.thought_logs_json,
                content=note,
                visited_date=target_date,
                companion_type=companion_type,
                mood=mood,
            )
        if cover_key is not None:
            existing.cover_key = cover_key
        if resolved_adcode and not existing.adcode:
            existing.adcode = resolved_adcode
        await self.db.flush()
        return existing, False

    async def light_city(self, user_id: int, payload: LightCityRequest) -> LightCityResponse:
        """手动点亮或追加打卡指定城市足迹。"""
        # 检查是否原本在心愿单中
        clean_city = payload.city.strip()
        catalog = find_city_in_catalog(clean_city)
        resolved_city = catalog.city if catalog and clean_city in catalog.aliases else clean_city
        prev_stmt = (
            select(CityFootprint.footprint_type)
            .where(
                CityFootprint.user_id == user_id,
                CityFootprint.city == resolved_city,
                CityFootprint.deleted_at.is_(None),
            )
            .limit(1)
        )
        prev_type = (await self.db.execute(prev_stmt)).scalar_one_or_none()
        was_wishlist = prev_type == "wishlist"

        fp, is_newly_lit = await self.ensure_city_lit(
            user_id=user_id,
            province=payload.province,
            city=payload.city,
            lng=payload.lng,
            lat=payload.lat,
            coord_type=payload.coord_type,
            visited_date=payload.visited_date,
            light_source="manual",
            note=payload.note,
            companion_type=payload.companion_type,
            mood=payload.mood,
            cover_key=payload.cover_key,
            adcode=payload.adcode,
            increment_visit_if_exists=True,
        )
        await self.db.commit()
        await self.db.refresh(fp)
        await self._invalidate_user_cache(user_id)

        counts, _ = await self._load_city_photo_stats(user_id)
        summary = await self._build_summary(user_id)
        return LightCityResponse(
            is_newly_lit=is_newly_lit,
            converted_from_wishlist=was_wishlist,
            footprint=self._to_city_item(fp, counts.get(fp.city, 0)),
            summary=summary,
        )

    async def add_wishlist_city(
        self,
        user_id: int,
        payload: WishlistCityRequest,
    ) -> WishlistCityResponse:
        """将未去过的城市加入「想去心愿单」。"""
        clean_city = payload.city.strip()
        catalog = find_city_in_catalog(clean_city)
        resolved_city = catalog.city if catalog and clean_city in catalog.aliases else clean_city
        resolved_province = (catalog.province if catalog else payload.province.strip()) or payload.province.strip()
        resolved_adcode = payload.adcode or (catalog.adcode if catalog else None)

        if payload.lng is not None or payload.lat is not None:
            if payload.lng is None or payload.lat is None:
                raise AppException(
                    code=ErrorCode.INVALID_COORDINATES,
                    message="经度与纬度必须成对提供",
                    http_status=400,
                )
            resolved_lng, resolved_lat = validate_china_coords(payload.lng, payload.lat, payload.coord_type)
        elif catalog is not None:
            resolved_lng, resolved_lat = catalog.lng, catalog.lat
        else:
            raise AppException(
                code=ErrorCode.INVALID_COORDINATES,
                message="该城市未内置默认中心坐标，请传入有效的国内经纬度",
                http_status=400,
            )

        stmt = (
            select(CityFootprint)
            .where(CityFootprint.user_id == user_id, CityFootprint.city == resolved_city)
            .order_by(CityFootprint.id.desc())
            .limit(1)
        )
        existing = (await self.db.execute(stmt)).scalar_one_or_none()
        is_newly_added = False
        already_visited = False

        if existing is not None and existing.deleted_at is None:
            if existing.footprint_type == "visited":
                already_visited = True
                fp = existing
            else:
                if payload.note is not None:
                    existing.note = payload.note
                fp = existing
        elif existing is not None and existing.deleted_at is not None:
            existing.deleted_at = None
            existing.footprint_type = "wishlist"
            existing.province = resolved_province
            existing.adcode = resolved_adcode or existing.adcode
            existing.lng = Decimal(str(resolved_lng))
            existing.lat = Decimal(str(resolved_lat))
            existing.visit_count = 0
            existing.first_visited_date = None
            existing.last_visited_date = None
            existing.light_source = "wishlist"
            existing.note = payload.note
            existing.thought_logs_json = None
            existing.cover_key = None
            fp = existing
            is_newly_added = True
        else:
            fp = CityFootprint(
                user_id=user_id,
                province=resolved_province,
                city=resolved_city,
                adcode=resolved_adcode,
                lng=Decimal(str(resolved_lng)),
                lat=Decimal(str(resolved_lat)),
                first_visited_date=None,
                last_visited_date=None,
                visit_count=0,
                light_source="wishlist",
                footprint_type="wishlist",
                note=payload.note,
            )
            self.db.add(fp)
            is_newly_added = True

        await self.db.commit()
        await self.db.refresh(fp)
        summary = await self._build_summary(user_id)
        counts, _ = await self._load_city_photo_stats(user_id)
        return WishlistCityResponse(
            is_newly_added=is_newly_added,
            already_visited=already_visited,
            item=self._to_city_item(fp, counts.get(fp.city, 0)),
            wishlist_count=summary.wishlist_count,
        )

    async def list_wishlist_cities(self, user_id: int) -> list[CityFootprintItem]:
        """获取当前用户的想去心愿单城市列表。"""
        stmt = (
            select(CityFootprint)
            .where(
                CityFootprint.user_id == user_id,
                CityFootprint.footprint_type == "wishlist",
                CityFootprint.deleted_at.is_(None),
            )
            .order_by(CityFootprint.created_at.desc(), CityFootprint.id.desc())
        )
        rows = list((await self.db.execute(stmt)).scalars().all())
        return [self._to_city_item(row, 0) for row in rows]

    async def add_thought_entry(
        self,
        user_id: int,
        footprint_id: int,
        payload: AddThoughtRequest,
    ) -> CityFootprintItem:
        """为已点亮城市追加一条新的旅途感想（多次重游保留完整时间轴）。"""
        stmt = select(CityFootprint).where(
            CityFootprint.id == footprint_id,
            CityFootprint.user_id == user_id,
            CityFootprint.footprint_type == "visited",
            CityFootprint.deleted_at.is_(None),
        )
        fp = (await self.db.execute(stmt)).scalar_one_or_none()
        if fp is None:
            raise AppException(
                code=ErrorCode.FOOTPRINT_NOT_FOUND,
                message="足迹记录不存在或已删除",
                http_status=404,
            )

        # 若此前仅有单条旧 note，先迁移到时间轴避免丢失
        current_logs = list(fp.thought_logs_json or [])
        if not current_logs and fp.note and fp.note.strip():
            current_logs = [
                {
                    "id": f"note_{fp.id}",
                    "visited_date": fp.last_visited_date.isoformat() if fp.last_visited_date else None,
                    "companion_type": None,
                    "mood": None,
                    "content": fp.note.strip(),
                    "created_at": format_cn_datetime(fp.updated_at or fp.created_at),
                }
            ]

        updated_logs = _append_thought_log(
            current_logs,
            content=payload.content,
            visited_date=payload.visited_date,
            companion_type=payload.companion_type,
            mood=payload.mood,
        )
        fp.thought_logs_json = updated_logs
        fp.note = payload.content[:300]
        if payload.visited_date is not None:
            if fp.first_visited_date is None or payload.visited_date < fp.first_visited_date:
                fp.first_visited_date = payload.visited_date
            if fp.last_visited_date is None or payload.visited_date > fp.last_visited_date:
                fp.last_visited_date = payload.visited_date

        await self.db.commit()
        await self.db.refresh(fp)
        counts, _ = await self._load_city_photo_stats(user_id)
        return self._to_city_item(fp, counts.get(fp.city, 0))

    async def delete_thought_entry(
        self,
        user_id: int,
        footprint_id: int,
        thought_id: str,
    ) -> CityFootprintItem:
        """删除某座城市感想时间轴中的单条记录。"""
        stmt = select(CityFootprint).where(
            CityFootprint.id == footprint_id,
            CityFootprint.user_id == user_id,
            CityFootprint.deleted_at.is_(None),
        )
        fp = (await self.db.execute(stmt)).scalar_one_or_none()
        if fp is None:
            raise AppException(
                code=ErrorCode.FOOTPRINT_NOT_FOUND,
                message="足迹记录不存在或已删除",
                http_status=404,
            )

        existing_logs = [
            entry for entry in (fp.thought_logs_json or []) if isinstance(entry, dict)
        ]
        if existing_logs:
            remaining = [entry for entry in existing_logs if str(entry.get("id")) != thought_id]
            fp.thought_logs_json = remaining
            fp.note = str(remaining[0].get("content"))[:300] if remaining else None
        elif thought_id in (f"note_{fp.id}", f"legacy_{fp.id}"):
            fp.note = None

        await self.db.commit()
        await self.db.refresh(fp)
        counts, _ = await self._load_city_photo_stats(user_id)
        return self._to_city_item(fp, counts.get(fp.city, 0))

    async def get_achievements(self, user_id: int) -> AchievementsResponse:
        """计算并返回用户的旅行成就勋章墙与旅人称号。"""
        fp_stmt = select(CityFootprint).where(
            CityFootprint.user_id == user_id,
            CityFootprint.footprint_type == "visited",
            CityFootprint.deleted_at.is_(None),
        )
        visited = list((await self.db.execute(fp_stmt)).scalars().all())
        photo_count = int(
            (
                await self.db.execute(
                    select(func.count(CityPhotoWall.id)).where(
                        CityPhotoWall.user_id == user_id,
                        CityPhotoWall.deleted_at.is_(None),
                    )
                )
            ).scalar_one()
            or 0
        )
        guide_count = int(
            (
                await self.db.execute(
                    select(func.count(TravelGuide.id)).where(
                        TravelGuide.user_id == user_id,
                        TravelGuide.deleted_at.is_(None),
                    )
                )
            ).scalar_one()
            or 0
        )
        achievements, rank = compute_travel_achievements(
            visited,
            photo_count=photo_count,
            guide_count=guide_count,
        )
        return AchievementsResponse(
            unlocked_count=sum(1 for a in achievements if a.unlocked),
            total_count=len(achievements),
            traveler_rank=rank,
            achievements=achievements,
        )

    async def list_lit_cities(self, user_id: int) -> LitCitiesResponse:
        """获取按省份分组的已点亮城市列表与全国覆盖率统计。"""
        stmt = (
            select(CityFootprint)
            .where(
                CityFootprint.user_id == user_id,
                CityFootprint.footprint_type == "visited",
                CityFootprint.deleted_at.is_(None),
            )
            .order_by(
                CityFootprint.province.asc(),
                CityFootprint.last_visited_date.desc(),
                CityFootprint.id.desc(),
            )
        )
        footprints = list((await self.db.execute(stmt)).scalars().all())
        counts, _ = await self._load_city_photo_stats(user_id)

        wishlist_count = int(
            (
                await self.db.execute(
                    select(func.count(CityFootprint.id)).where(
                        CityFootprint.user_id == user_id,
                        CityFootprint.footprint_type == "wishlist",
                        CityFootprint.deleted_at.is_(None),
                    )
                )
            ).scalar_one()
            or 0
        )

        grouped: dict[str, list[CityFootprintItem]] = defaultdict(list)
        for fp in footprints:
            grouped[fp.province].append(self._to_city_item(fp, counts.get(fp.city, 0)))

        provinces = [
            ProvinceFootprintGroup(
                province=prov,
                city_count=len(items),
                cities=items,
            )
            for prov, items in grouped.items()
        ]
        province_count = len(provinces)
        city_count = len(footprints)
        coverage = round(min(1.0, province_count / TOTAL_CHINA_PROVINCES), 4)
        return LitCitiesResponse(
            province_count=province_count,
            city_count=city_count,
            wishlist_count=wishlist_count,
            total_china_provinces=TOTAL_CHINA_PROVINCES,
            province_coverage_rate=coverage,
            provinces=provinces,
        )

    async def get_global_footprints(
        self,
        user_id: int,
        *,
        province: str | None = None,
        city: str | None = None,
        bbox: str | None = None,
        year: int | None = None,
    ) -> GlobalFootprintResponse:
        """获取全局国内足迹地图标点、心愿单星点、勋章与聚合统计（支持省市、bbox 与年份过滤）。"""
        stmt = select(CityFootprint).where(
            CityFootprint.user_id == user_id,
            CityFootprint.deleted_at.is_(None),
        )
        if province and province.strip():
            stmt = stmt.where(CityFootprint.province == province.strip())
        if city and city.strip():
            clean_q_city = city.strip()
            q_catalog = find_city_in_catalog(clean_q_city)
            norm_q_city = q_catalog.city if q_catalog and clean_q_city in q_catalog.aliases else clean_q_city
            stmt = stmt.where(CityFootprint.city == norm_q_city)
        if bbox and bbox.strip():
            min_lng, min_lat, max_lng, max_lat = _parse_bbox(bbox)
            stmt = stmt.where(
                CityFootprint.lng >= Decimal(str(min_lng)),
                CityFootprint.lng <= Decimal(str(max_lng)),
                CityFootprint.lat >= Decimal(str(min_lat)),
                CityFootprint.lat <= Decimal(str(max_lat)),
            )

        stmt = stmt.order_by(CityFootprint.last_visited_date.desc(), CityFootprint.id.desc())
        all_rows = list((await self.db.execute(stmt)).scalars().all())
        counts, previews = await self._load_city_photo_stats(user_id)

        visited_rows: list[CityFootprint] = []
        markers: list[FootprintMarker] = []
        wishlist_markers: list[FootprintMarker] = []

        for fp in all_rows:
            if fp.footprint_type == "wishlist":
                wishlist_markers.append(self._to_marker(fp, counts, previews))
                continue
            visited_rows.append(fp)
            if year is not None:
                match_year = (fp.last_visited_date and fp.last_visited_date.year == year) or (
                    fp.first_visited_date and fp.first_visited_date.year == year
                )
                if not match_year:
                    continue
            markers.append(self._to_marker(fp, counts, previews))

        summary = await self._build_summary(user_id)
        all_visited_rows = visited_rows
        if province or city or bbox:
            all_visited_stmt = select(CityFootprint).where(
                CityFootprint.user_id == user_id,
                CityFootprint.footprint_type == "visited",
                CityFootprint.deleted_at.is_(None),
            )
            all_visited_rows = list((await self.db.execute(all_visited_stmt)).scalars().all())
        guide_count = int(
            (
                await self.db.execute(
                    select(func.count(TravelGuide.id)).where(
                        TravelGuide.user_id == user_id,
                        TravelGuide.deleted_at.is_(None),
                    )
                )
            ).scalar_one()
            or 0
        )
        achievements, _ = compute_travel_achievements(
            all_visited_rows,
            photo_count=summary.photo_count,
            guide_count=guide_count,
        )
        return GlobalFootprintResponse(
            summary=summary,
            markers=markers,
            wishlist_markers=wishlist_markers,
            achievements=achievements,
        )

    async def update_footprint(
        self,
        user_id: int,
        footprint_id: int,
        payload: UpdateFootprintRequest,
    ) -> CityFootprintItem:
        """编辑个人已点亮城市足迹的备注、到访日期、坐标或封面图。"""
        stmt = select(CityFootprint).where(
            CityFootprint.id == footprint_id,
            CityFootprint.user_id == user_id,
            CityFootprint.deleted_at.is_(None),
        )
        fp = (await self.db.execute(stmt)).scalar_one_or_none()
        if fp is None:
            raise AppException(
                code=ErrorCode.FOOTPRINT_NOT_FOUND,
                message="足迹点亮记录不存在或已删除",
                http_status=404,
            )

        if payload.lng is not None or payload.lat is not None:
            if payload.lng is None or payload.lat is None:
                raise AppException(
                    code=ErrorCode.INVALID_COORDINATES,
                    message="经度与纬度必须成对提供",
                    http_status=400,
                )
            valid_lng, valid_lat = validate_china_coords(payload.lng, payload.lat)
            fp.lng = Decimal(str(valid_lng))
            fp.lat = Decimal(str(valid_lat))

        if payload.visited_date is not None:
            fp.last_visited_date = payload.visited_date
            if fp.first_visited_date is None or payload.visited_date < fp.first_visited_date:
                fp.first_visited_date = payload.visited_date
        if "note" in payload.model_fields_set:
            fp.note = payload.note
            if payload.note:
                logs = list(fp.thought_logs_json or [])
                if logs and isinstance(logs[0], dict):
                    logs[0] = {**logs[0], "content": payload.note}
                    fp.thought_logs_json = logs
                else:
                    fp.thought_logs_json = _append_thought_log(
                        logs,
                        content=payload.note,
                        visited_date=fp.last_visited_date,
                    )
        if "cover_key" in payload.model_fields_set:
            fp.cover_key = assert_user_owned_media_key(user_id, payload.cover_key)

        await self.db.commit()
        await self.db.refresh(fp)
        await self._invalidate_user_cache(user_id)

        counts, _ = await self._load_city_photo_stats(user_id)
        return self._to_city_item(fp, counts.get(fp.city, 0))

    async def delete_footprint(
        self,
        user_id: int,
        footprint_id: int,
        *,
        expected_type: str | None = None,
    ) -> DeleteFootprintResponse:
        """取消点亮或移出心愿单（逻辑软删除）。"""
        stmt = select(CityFootprint).where(
            CityFootprint.id == footprint_id,
            CityFootprint.user_id == user_id,
            CityFootprint.deleted_at.is_(None),
        )
        if expected_type is not None:
            stmt = stmt.where(CityFootprint.footprint_type == expected_type)
        fp = (await self.db.execute(stmt)).scalar_one_or_none()
        if fp is None:
            raise AppException(
                code=ErrorCode.FOOTPRINT_NOT_FOUND,
                message="足迹点亮记录不存在或已删除",
                http_status=404,
            )

        fp.deleted_at = _utcnow_naive()
        await self.db.commit()
        await self._invalidate_user_cache(user_id)
        return DeleteFootprintResponse(deleted_footprint_id=fp.id)
