"""单次旅程与 Day 1/Day 2 时间轴业务服务层。"""

from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal

from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException, ErrorCode
from app.models.city_photo_wall import CityPhotoWall
from app.models.memory_node import MemoryNode
from app.models.travel_guide import TravelGuide
from app.models.trip import Trip
from app.schemas.common import format_cn_datetime
from app.schemas.guide import GuideDetailItem
from app.schemas.trip import (
    CreateTripNodeRequest,
    CreateTripRequest,
    DeleteTripNodeResponse,
    DeleteTripResponse,
    TripDayGroup,
    TripDetailItem,
    TripNodeItem,
    TripSummaryItem,
    UpdateTripRequest,
)
from app.services.footprint_service import FootprintService, validate_china_coords
from app.services.guide_service import GuideService
from app.utils.city_catalog import find_city_in_catalog


def _utcnow_naive() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class TripService:
    """跨城完整旅程管理与 Day 1/Day 2 行程时间轴服务。"""

    def __init__(self, db: AsyncSession, redis_client: Redis | None = None) -> None:
        self.db = db
        self.redis = redis_client
        self.footprint_service = FootprintService(db=db, redis_client=redis_client)

    def _to_summary(self, row: Trip) -> TripSummaryItem:
        return TripSummaryItem(
            id=row.id,
            title=row.title,
            status="completed" if row.status == "completed" else "ongoing",
            start_date=row.start_date.isoformat() if row.start_date else None,
            end_date=row.end_date.isoformat() if row.end_date else None,
            cities=list(row.cities_json or []),
            companion_type=row.companion_type,
            description=row.description,
            node_count=row.node_count,
            photo_count=row.photo_count,
            created_at=format_cn_datetime(row.created_at),
            updated_at=format_cn_datetime(row.updated_at),
        )

    async def _get_owned_trip(self, user_id: int, trip_id: int) -> Trip:
        stmt = select(Trip).where(
            Trip.id == trip_id,
            Trip.user_id == user_id,
            Trip.deleted_at.is_(None),
        )
        trip = (await self.db.execute(stmt)).scalar_one_or_none()
        if trip is None:
            raise AppException(
                code=ErrorCode.TRIP_NOT_FOUND,
                message="旅程不存在或已删除",
                http_status=404,
            )
        return trip

    async def create_trip(self, user_id: int, payload: CreateTripRequest) -> TripSummaryItem:
        if payload.start_date and payload.end_date and payload.end_date < payload.start_date:
            raise AppException(
                code=ErrorCode.INVALID_TRIP_DATE_RANGE,
                message="返程日期不能早于出发日期",
                http_status=400,
            )

        trip = Trip(
            user_id=user_id,
            title=payload.title,
            status=payload.status,
            start_date=payload.start_date,
            end_date=payload.end_date,
            cities_json=payload.cities,
            companion_type=payload.companion_type,
            description=payload.description,
        )
        self.db.add(trip)
        await self.db.commit()
        await self.db.refresh(trip)
        return self._to_summary(trip)

    async def list_trips(self, user_id: int, status: str | None = None) -> list[TripSummaryItem]:
        stmt = select(Trip).where(Trip.user_id == user_id, Trip.deleted_at.is_(None))
        if status in ("ongoing", "completed"):
            stmt = stmt.where(Trip.status == status)
        stmt = stmt.order_by(Trip.start_date.desc(), Trip.id.desc())
        rows = list((await self.db.execute(stmt)).scalars().all())
        return [self._to_summary(r) for r in rows]

    async def get_trip_detail(self, user_id: int, trip_id: int) -> TripDetailItem:
        trip = await self._get_owned_trip(user_id, trip_id)
        stmt = (
            select(MemoryNode)
            .where(MemoryNode.trip_id == trip.id, MemoryNode.deleted_at.is_(None))
            .order_by(MemoryNode.record_date.asc(), MemoryNode.happened_at.asc(), MemoryNode.id.asc())
        )
        nodes = list((await self.db.execute(stmt)).scalars().all())

        by_date: dict[str, list[MemoryNode]] = defaultdict(list)
        for n in nodes:
            by_date[n.record_date.isoformat()].append(n)

        first_node_date = nodes[0].record_date if nodes else None
        if trip.start_date and first_node_date:
            base_date = min(trip.start_date, first_node_date)
        else:
            base_date = trip.start_date or first_node_date
        day_groups: list[TripDayGroup] = []
        for idx, (date_str, day_nodes) in enumerate(sorted(by_date.items()), start=1):
            day_num = (
                max(1, (day_nodes[0].record_date - base_date).days + 1)
                if base_date is not None
                else idx
            )
            day_cities: list[str] = []
            node_items: list[TripNodeItem] = []
            for n in day_nodes:
                if n.city and n.city not in day_cities:
                    day_cities.append(n.city)
                node_items.append(
                    TripNodeItem(
                        id=n.id,
                        trip_id=n.trip_id,
                        record_date=n.record_date.isoformat(),
                        day_index=day_num,
                        province=n.province,
                        city=n.city,
                        location_name=n.location_name,
                        content=n.content,
                        mood=n.mood,
                        tags=list(n.tags_json or []),
                        lng=float(n.lng) if n.lng is not None else None,
                        lat=float(n.lat) if n.lat is not None else None,
                        created_at=format_cn_datetime(n.created_at),
                    )
                )
            day_groups.append(
                TripDayGroup(
                    day_index=day_num,
                    date=date_str,
                    cities=day_cities,
                    nodes=node_items,
                )
            )

        return TripDetailItem(
            **self._to_summary(trip).model_dump(),
            days=day_groups,
        )

    async def update_trip(
        self,
        user_id: int,
        trip_id: int,
        payload: UpdateTripRequest,
    ) -> TripSummaryItem:
        trip = await self._get_owned_trip(user_id, trip_id)
        fields = payload.model_fields_set
        next_start = payload.start_date if "start_date" in fields else trip.start_date
        next_end = payload.end_date if "end_date" in fields else trip.end_date
        if next_start and next_end and next_end < next_start:
            raise AppException(
                code=ErrorCode.INVALID_TRIP_DATE_RANGE,
                message="返程日期不能早于出发日期",
                http_status=400,
            )

        if "title" in fields and payload.title:
            trip.title = payload.title.strip()
        if "status" in fields and payload.status:
            trip.status = payload.status
        if "start_date" in fields:
            trip.start_date = payload.start_date
        if "end_date" in fields:
            trip.end_date = payload.end_date
        if "cities" in fields and payload.cities is not None:
            trip.cities_json = payload.cities
        if "companion_type" in fields:
            trip.companion_type = payload.companion_type
        if "description" in fields:
            trip.description = payload.description.strip() if payload.description else None

        await self.db.commit()
        await self.db.refresh(trip)
        return self._to_summary(trip)

    async def delete_trip(self, user_id: int, trip_id: int) -> DeleteTripResponse:
        trip = await self._get_owned_trip(user_id, trip_id)
        now = _utcnow_naive()
        trip.deleted_at = now
        nodes_stmt = select(MemoryNode).where(
            MemoryNode.trip_id == trip.id,
            MemoryNode.deleted_at.is_(None),
        )
        for n in (await self.db.execute(nodes_stmt)).scalars().all():
            n.deleted_at = now
        await self.db.commit()
        return DeleteTripResponse(deleted_trip_id=trip.id)

    async def add_node(
        self,
        user_id: int,
        trip_id: int,
        payload: CreateTripNodeRequest,
    ) -> TripNodeItem:
        trip = await self._get_owned_trip(user_id, trip_id)
        catalog = find_city_in_catalog(payload.city)
        resolved_city = catalog.city if catalog and payload.city in catalog.aliases else payload.city
        resolved_province = payload.province or (catalog.province if catalog else None)

        gcj_lng: float | None = None
        gcj_lat: float | None = None
        if payload.lng is not None or payload.lat is not None:
            if payload.lng is None or payload.lat is None:
                raise AppException(
                    code=ErrorCode.INVALID_COORDINATES,
                    message="经度与纬度必须成对提供",
                    http_status=400,
                )
            gcj_lng, gcj_lat = validate_china_coords(payload.lng, payload.lat)
        elif catalog is not None:
            gcj_lng, gcj_lat = catalog.lng, catalog.lat

        cleaned_content = payload.content.strip() if payload.content else None
        happened = datetime(
            payload.record_date.year,
            payload.record_date.month,
            payload.record_date.day,
            12,
            0,
            0,
        )
        node = MemoryNode(
            user_id=user_id,
            trip_id=trip.id,
            happened_at=happened,
            record_date=payload.record_date,
            content=cleaned_content or None,
            mood=payload.mood,
            tags_json=payload.tags,
            location_name=payload.location_name,
            province=resolved_province,
            city=resolved_city,
            lng=Decimal(str(gcj_lng)) if gcj_lng is not None else None,
            lat=Decimal(str(gcj_lat)) if gcj_lat is not None else None,
            has_location=1 if (gcj_lng is not None and gcj_lat is not None) else 0,
            source="manual",
        )
        self.db.add(node)

        # 同步旅程途经城市与起止日期
        cities = list(trip.cities_json or [])
        if resolved_city not in cities:
            cities.append(resolved_city)
            trip.cities_json = cities
        if trip.start_date is None or payload.record_date < trip.start_date:
            trip.start_date = payload.record_date
        if trip.end_date is None or payload.record_date > trip.end_date:
            trip.end_date = payload.record_date
        trip.node_count = int(trip.node_count or 0) + 1

        if payload.auto_light_city and resolved_province and gcj_lng is not None and gcj_lat is not None:
            await self.footprint_service.ensure_city_lit(
                user_id=user_id,
                province=resolved_province,
                city=resolved_city,
                lng=gcj_lng,
                lat=gcj_lat,
                coord_type="gcj02",
                visited_date=payload.record_date,
                light_source="trip",
                note=cleaned_content[:300] if cleaned_content else None,
                increment_visit_if_exists=False,
            )

        await self.db.commit()
        await self.db.refresh(node)

        base_date = trip.start_date or payload.record_date
        day_index = max(1, (node.record_date - base_date).days + 1)
        return TripNodeItem(
            id=node.id,
            trip_id=node.trip_id,
            record_date=node.record_date.isoformat(),
            day_index=day_index,
            province=node.province,
            city=node.city,
            location_name=node.location_name,
            content=node.content,
            mood=node.mood,
            tags=list(node.tags_json or []),
            lng=float(node.lng) if node.lng is not None else None,
            lat=float(node.lat) if node.lat is not None else None,
            created_at=format_cn_datetime(node.created_at),
        )

    async def delete_node(
        self,
        user_id: int,
        trip_id: int,
        node_id: int,
    ) -> DeleteTripNodeResponse:
        trip = await self._get_owned_trip(user_id, trip_id)
        stmt = select(MemoryNode).where(
            MemoryNode.id == node_id,
            MemoryNode.trip_id == trip.id,
            MemoryNode.user_id == user_id,
            MemoryNode.deleted_at.is_(None),
        )
        node = (await self.db.execute(stmt)).scalar_one_or_none()
        if node is None:
            raise AppException(
                code=ErrorCode.NODE_NOT_FOUND,
                message="行程节点不存在或已删除",
                http_status=404,
            )
        node.deleted_at = _utcnow_naive()
        remaining_count = int(
            (
                await self.db.execute(
                    select(func.count(MemoryNode.id)).where(
                        MemoryNode.trip_id == trip.id,
                        MemoryNode.deleted_at.is_(None),
                        MemoryNode.id != node.id,
                    )
                )
            ).scalar_one()
            or 0
        )
        trip.node_count = remaining_count
        await self.db.commit()
        return DeleteTripNodeResponse(deleted_node_id=node.id)

    async def generate_guide_from_trip(
        self,
        user_id: int,
        trip_id: int,
    ) -> GuideDetailItem:
        """一键将旅程 Day 1 → Day N 时间轴与沿途照片墙自动整理为可编辑/分享的旅游攻略。"""
        detail = await self.get_trip_detail(user_id, trip_id)
        primary_city = detail.cities[0] if detail.cities else (
            detail.days[0].cities[0] if detail.days and detail.days[0].cities else "国内漫游"
        )
        catalog = find_city_in_catalog(primary_city)
        resolved_city = catalog.city if catalog else primary_city
        resolved_province = catalog.province if catalog else (
            detail.days[0].nodes[0].province
            if detail.days and detail.days[0].nodes
            else None
        )

        # 计算天数
        days_count: int | None = None
        if detail.days:
            days_count = max(len(detail.days), detail.days[-1].day_index)
        elif detail.start_date and detail.end_date:
            from datetime import date as _date

            diff = (_date.fromisoformat(detail.end_date) - _date.fromisoformat(detail.start_date)).days + 1
            if 1 <= diff <= 60:
                days_count = diff

        # 自动匹配途经城市的实拍照片墙插图（最多 6 张）
        city_candidates = list(dict.fromkeys([resolved_city, *detail.cities]))
        photo_stmt = (
            select(CityPhotoWall)
            .where(
                CityPhotoWall.user_id == user_id,
                CityPhotoWall.city.in_(city_candidates),
                CityPhotoWall.deleted_at.is_(None),
            )
            .order_by(CityPhotoWall.is_city_cover.desc(), CityPhotoWall.taken_at.desc(), CityPhotoWall.id.desc())
            .limit(6)
        )
        matched_photos = list((await self.db.execute(photo_stmt)).scalars().all())
        photo_ids = [p.id for p in matched_photos]
        cover_key = matched_photos[0].thumb_key if matched_photos else None

        # 组装结构化 Markdown 正文与亮点
        md_lines: list[str] = [
            f"# {detail.title}",
            "",
            "## 行程概览",
            f"- **出发时间**：{detail.start_date or '待定'}{f' ~ {detail.end_date}' if detail.end_date else ''}",
        ]
        if detail.cities:
            md_lines.append(f"- **途经城市**：{' → '.join(detail.cities)}")
        if days_count:
            md_lines.append(f"- **行程天数**：{days_count} 天")
        if detail.description:
            md_lines.extend(["", detail.description])

        highlights: list[str] = []
        tags: list[str] = ["行程复盘"]
        if len(detail.cities) >= 2:
            tags.append("跨城路线")
        for day in detail.days:
            city_text = f" · {' → '.join(day.cities)}" if day.cities else ""
            md_lines.extend(["", f"## Day {day.day_index}（{day.date}）{city_text}"])
            for node in day.nodes:
                loc = node.location_name or node.city or "打卡点"
                line = f"- **{loc}**"
                if node.city:
                    line += f"（{node.city}）"
                if node.content:
                    line += f"：{node.content}"
                md_lines.append(line)
                if len(highlights) < 5:
                    snippet = f"Day {day.day_index} 打卡「{loc}」"
                    if snippet not in highlights:
                        highlights.append(snippet)
                for t in node.tags:
                    if t not in tags and len(tags) < 6:
                        tags.append(t)

        if not detail.days:
            md_lines.extend(["", "## 行程笔记", "- 这趟旅程刚刚开启，欢迎继续补充沿途打卡地与美食体验！"])

        summary_parts = [f"串联 {len(detail.cities)} 座城市"] if detail.cities else []
        if days_count:
            summary_parts.append(f"{days_count} 天行程")
        if detail.node_count:
            summary_parts.append(f"{detail.node_count} 个实踩打卡点")
        summary = (detail.description or ("，".join(summary_parts) + "，由「出发鸭」旅程时间轴一键生成。"))[:300]

        guide = TravelGuide(
            user_id=user_id,
            province=resolved_province,
            city=resolved_city,
            title=f"{detail.title}｜实踩攻略"[:100],
            summary=summary,
            content="\n".join(md_lines)[:18_000],
            days=days_count,
            budget=None,
            companion_type=detail.companion_type,
            tags_json=tags[:6],
            highlights_json=highlights[:5],
            cover_key=cover_key,
            photo_ids_json=photo_ids or None,
            source_type="manual",
            status="draft",
        )
        self.db.add(guide)
        await self.db.commit()
        await self.db.refresh(guide)
        guide_service = GuideService(db=self.db)
        return await guide_service.get_guide_detail(user_id, guide.id)
