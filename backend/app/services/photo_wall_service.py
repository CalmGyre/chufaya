"""城市旅行照片墙存档业务服务层。"""

import logging
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal

from redis.asyncio import Redis
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppException, ErrorCode
from app.core.storage import assert_user_owned_media_key, storage_client
from app.models.city_footprint import CityFootprint
from app.models.city_photo_wall import CityPhotoWall
from app.schemas.common import CN_TIMEZONE, PageData, format_cn_datetime
from app.schemas.photo_wall import (
    BatchArchivePhotosRequest,
    BatchArchivePhotosResponse,
    CityPhotoWallGroup,
    CityPhotoWallGroupsResponse,
    DeletePhotoWallItemResponse,
    PhotoWallItem,
    SetCityCoverResponse,
    UpdatePhotoWallItemRequest,
)
from app.services.footprint_service import FootprintService, validate_china_coords
from app.utils.city_catalog import find_city_in_catalog
from app.utils.query import escape_like

logger = logging.getLogger(__name__)
MAX_ARCHIVE_BATCH_SIZE = 50
ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/png", "image/webp", "image/heic"}


def _utcnow_naive() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _to_utc_naive(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(UTC).replace(tzinfo=None)


class PhotoWallService:
    """城市旅行照片墙存档、按城聚合、封面设置与增删改查服务。"""

    def __init__(self, db: AsyncSession, redis_client: Redis | None = None) -> None:
        self.db = db
        self.redis = redis_client
        self.footprint_service = FootprintService(db=db, redis_client=redis_client)

    def _to_item(self, row: CityPhotoWall) -> PhotoWallItem:
        return PhotoWallItem(
            id=row.id,
            footprint_id=row.footprint_id,
            province=row.province,
            city=row.city,
            location_name=row.location_name,
            title=row.title,
            caption=row.caption,
            image_url=storage_client.build_public_url(row.object_key),
            thumb_url=storage_client.build_public_url(row.thumb_key),
            width=row.width,
            height=row.height,
            file_size=row.file_size,
            mime_type=row.mime_type,
            taken_at=format_cn_datetime(row.taken_at),
            lng=float(row.lng) if row.lng is not None else None,
            lat=float(row.lat) if row.lat is not None else None,
            tags=list(row.tags_json or []),
            is_city_cover=bool(row.is_city_cover),
            created_at=format_cn_datetime(row.created_at),
            updated_at=format_cn_datetime(row.updated_at),
        )

    async def archive_photos(
        self,
        user_id: int,
        payload: BatchArchivePhotosRequest,
    ) -> BatchArchivePhotosResponse:
        """单张或批量存档照片至指定城市照片墙，并可选自动点亮该城市足迹。"""
        if len(payload.photos) > MAX_ARCHIVE_BATCH_SIZE:
            raise AppException(
                code=ErrorCode.PHOTO_LIMIT_EXCEEDED,
                message=f"单次存档照片数量不能超过 {MAX_ARCHIVE_BATCH_SIZE} 张",
                http_status=400,
            )

        clean_city = payload.city.strip()
        catalog = find_city_in_catalog(clean_city)
        city = catalog.city if catalog and clean_city in catalog.aliases else clean_city
        province = (catalog.province if catalog else payload.province.strip()) or payload.province.strip()

        validated_coords: list[tuple[float | None, float | None]] = []
        first_valid_coord: tuple[float, float] | None = None
        latest_taken_utc: datetime | None = None
        cover_index: int | None = None

        for idx, item in enumerate(payload.photos):
            assert_user_owned_media_key(user_id, item.object_key)
            assert_user_owned_media_key(user_id, item.thumb_key)
            if item.mime_type.strip().lower() not in ALLOWED_IMAGE_MIMES:
                raise AppException(
                    code=ErrorCode.UNSUPPORTED_MEDIA_TYPE,
                    message=f"不支持的图片格式：{item.mime_type}",
                    http_status=400,
                )
            if item.file_size is not None and item.file_size > settings.MAX_UPLOAD_IMAGE_BYTES:
                limit_mb = settings.MAX_UPLOAD_IMAGE_BYTES // (1024 * 1024)
                raise AppException(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=f"单张图片大小不能超过 {limit_mb}MB",
                    http_status=400,
                )
            if item.lng is not None or item.lat is not None:
                if item.lng is None or item.lat is None:
                    raise AppException(
                        code=ErrorCode.INVALID_COORDINATES,
                        message="照片经纬度必须成对提供",
                        http_status=400,
                    )
                gcj_lng, gcj_lat = validate_china_coords(item.lng, item.lat, item.coord_type)
                validated_coords.append((gcj_lng, gcj_lat))
                if first_valid_coord is None:
                    first_valid_coord = (gcj_lng, gcj_lat)
            else:
                validated_coords.append((None, None))

            taken_utc = _to_utc_naive(item.taken_at)
            if taken_utc is not None and (latest_taken_utc is None or taken_utc > latest_taken_utc):
                latest_taken_utc = taken_utc

            if item.is_city_cover:
                cover_index = idx

        # 检查该城市是否已有封面照
        existing_cover_stmt = select(CityPhotoWall).where(
            CityPhotoWall.user_id == user_id,
            CityPhotoWall.city == city,
            CityPhotoWall.is_city_cover == 1,
            CityPhotoWall.deleted_at.is_(None),
        )
        existing_covers = list((await self.db.execute(existing_cover_stmt)).scalars().all())
        if cover_index is not None:
            for old_cover in existing_covers:
                old_cover.is_city_cover = 0
        elif not existing_covers:
            cover_index = 0

        footprint_id: int | None = None
        city_auto_lit = False
        chosen_cover_key = (
            payload.photos[cover_index].thumb_key if cover_index is not None else None
        )

        if payload.auto_light_city:
            visited_date = (
                latest_taken_utc.replace(tzinfo=UTC).astimezone(CN_TIMEZONE).date()
                if latest_taken_utc is not None
                else None
            )
            fp_lng = first_valid_coord[0] if first_valid_coord else None
            fp_lat = first_valid_coord[1] if first_valid_coord else None
            fp, newly_lit = await self.footprint_service.ensure_city_lit(
                user_id=user_id,
                province=province,
                city=city,
                lng=fp_lng,
                lat=fp_lat,
                coord_type="gcj02",
                visited_date=visited_date,
                light_source="photo_wall",
                cover_key=chosen_cover_key if (cover_index is not None) else None,
                increment_visit_if_exists=False,
            )
            footprint_id = fp.id
            city_auto_lit = newly_lit
        else:
            existing_fp_stmt = (
                select(CityFootprint.id)
                .where(
                    CityFootprint.user_id == user_id,
                    CityFootprint.city == city,
                    CityFootprint.footprint_type == "visited",
                    CityFootprint.deleted_at.is_(None),
                )
                .limit(1)
            )
            footprint_id = (await self.db.execute(existing_fp_stmt)).scalar_one_or_none()

        created_rows: list[CityPhotoWall] = []
        for idx, item in enumerate(payload.photos):
            gcj_lng, gcj_lat = validated_coords[idx]
            row = CityPhotoWall(
                user_id=user_id,
                footprint_id=footprint_id,
                province=province,
                city=city,
                location_name=item.location_name,
                title=item.title,
                caption=item.caption,
                object_key=item.object_key,
                thumb_key=item.thumb_key,
                width=item.width,
                height=item.height,
                file_size=item.file_size,
                mime_type=item.mime_type.lower(),
                taken_at=_to_utc_naive(item.taken_at),
                lng=Decimal(str(gcj_lng)) if gcj_lng is not None else None,
                lat=Decimal(str(gcj_lat)) if gcj_lat is not None else None,
                tags_json=item.tags,
                is_city_cover=1 if idx == cover_index else 0,
                sort_order=idx,
            )
            self.db.add(row)
            created_rows.append(row)

        await self.db.commit()
        for row in created_rows:
            await self.db.refresh(row)

        if self.redis is not None:
            try:
                await self.redis.delete(f"user:stats:{user_id}")
            except Exception as exc:  # noqa: BLE001
                logger.debug("Failed to invalidate user stats cache: %s", exc)

        return BatchArchivePhotosResponse(
            province=province,
            city=city,
            footprint_id=footprint_id,
            city_auto_lit=city_auto_lit,
            archived_count=len(created_rows),
            items=[self._to_item(row) for row in created_rows],
        )

    async def list_city_groups(
        self,
        user_id: int,
        *,
        province: str | None = None,
        q: str | None = None,
    ) -> CityPhotoWallGroupsResponse:
        """按城市聚合已存档的照片墙分组封面列表。"""
        stmt = select(CityPhotoWall).where(
            CityPhotoWall.user_id == user_id,
            CityPhotoWall.deleted_at.is_(None),
        )
        if province and province.strip():
            stmt = stmt.where(CityPhotoWall.province == province.strip())
        if q and q.strip():
            keyword = f"%{escape_like(q.strip())}%"
            stmt = stmt.where(
                or_(
                    CityPhotoWall.city.like(keyword, escape="\\"),
                    CityPhotoWall.province.like(keyword, escape="\\"),
                    CityPhotoWall.location_name.like(keyword, escape="\\"),
                    CityPhotoWall.title.like(keyword, escape="\\"),
                    CityPhotoWall.caption.like(keyword, escape="\\"),
                )
            )

        stmt = stmt.order_by(
            CityPhotoWall.is_city_cover.desc(),
            CityPhotoWall.taken_at.desc(),
            CityPhotoWall.id.desc(),
        )
        rows = list((await self.db.execute(stmt)).scalars().all())

        grouped: dict[str, list[CityPhotoWall]] = defaultdict(list)
        for row in rows:
            grouped[row.city].append(row)

        groups: list[CityPhotoWallGroup] = []
        for city_name, city_rows in grouped.items():
            cover = next((r for r in city_rows if r.is_city_cover == 1), city_rows[0])
            taken_dates = [r.taken_at for r in city_rows if r.taken_at is not None]
            latest_taken = max(taken_dates) if taken_dates else cover.created_at
            tag_set: list[str] = []
            for r in city_rows:
                for tag in r.tags_json or []:
                    if tag not in tag_set and len(tag_set) < 6:
                        tag_set.append(tag)
            groups.append(
                CityPhotoWallGroup(
                    province=cover.province,
                    city=city_name,
                    footprint_id=cover.footprint_id,
                    photo_count=len(city_rows),
                    cover_photo_id=cover.id,
                    cover_thumb_url=storage_client.build_public_url(cover.thumb_key),
                    latest_taken_at=format_cn_datetime(latest_taken),
                    tags=tag_set,
                )
            )

        groups.sort(key=lambda g: (g.photo_count, g.latest_taken_at or ""), reverse=True)
        return CityPhotoWallGroupsResponse(
            total_cities=len(groups),
            total_photos=len(rows),
            cities=groups,
        )

    async def list_photos(
        self,
        user_id: int,
        *,
        city: str | None = None,
        province: str | None = None,
        tag: str | None = None,
        q: str | None = None,
        order: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> PageData[PhotoWallItem]:
        """分页查询城市旅行照片墙存档列表。"""
        base_stmt = select(CityPhotoWall).where(
            CityPhotoWall.user_id == user_id,
            CityPhotoWall.deleted_at.is_(None),
        )
        if city and city.strip():
            catalog = find_city_in_catalog(city)
            target_city = catalog.city if catalog and city.strip() in catalog.aliases else city.strip()
            base_stmt = base_stmt.where(CityPhotoWall.city == target_city)
        if province and province.strip():
            base_stmt = base_stmt.where(CityPhotoWall.province == province.strip())
        if q and q.strip():
            keyword = f"%{escape_like(q.strip())}%"
            base_stmt = base_stmt.where(
                or_(
                    CityPhotoWall.title.like(keyword, escape="\\"),
                    CityPhotoWall.caption.like(keyword, escape="\\"),
                    CityPhotoWall.location_name.like(keyword, escape="\\"),
                    CityPhotoWall.city.like(keyword, escape="\\"),
                )
            )

        if order == "asc":
            base_stmt = base_stmt.order_by(CityPhotoWall.taken_at.asc(), CityPhotoWall.id.asc())
        else:
            base_stmt = base_stmt.order_by(CityPhotoWall.taken_at.desc(), CityPhotoWall.id.desc())

        if tag and tag.strip():
            # JSON 标签跨方言（MySQL/SQLite）安全过滤
            all_rows = list((await self.db.execute(base_stmt)).scalars().all())
            target_tag = tag.strip()
            filtered = [r for r in all_rows if target_tag in (r.tags_json or [])]
            total = len(filtered)
            start = (page - 1) * page_size
            paged = filtered[start : start + page_size]
        else:
            count_stmt = select(func.count()).select_from(base_stmt.subquery())
            total = int((await self.db.execute(count_stmt)).scalar_one() or 0)
            paged_stmt = base_stmt.offset((page - 1) * page_size).limit(page_size)
            paged = list((await self.db.execute(paged_stmt)).scalars().all())

        return PageData[PhotoWallItem](
            items=[self._to_item(r) for r in paged],
            page=page,
            page_size=page_size,
            total=total,
            has_more=(page * page_size) < total,
        )

    async def get_photo_detail(self, user_id: int, photo_id: int) -> PhotoWallItem:
        """获取单张照片墙存档详情。"""
        row = await self._get_owned_photo(user_id, photo_id)
        return self._to_item(row)

    async def update_photo(
        self,
        user_id: int,
        photo_id: int,
        payload: UpdatePhotoWallItemRequest,
    ) -> PhotoWallItem:
        """编辑照片墙存档信息。"""
        row = await self._get_owned_photo(user_id, photo_id)
        if payload.lng is not None or payload.lat is not None:
            if payload.lng is None or payload.lat is None:
                raise AppException(
                    code=ErrorCode.INVALID_COORDINATES,
                    message="经纬度必须成对提供",
                    http_status=400,
                )
            gcj_lng, gcj_lat = validate_china_coords(payload.lng, payload.lat, payload.coord_type)
            row.lng = Decimal(str(gcj_lng))
            row.lat = Decimal(str(gcj_lat))

        if "title" in payload.model_fields_set:
            row.title = payload.title
        if "caption" in payload.model_fields_set:
            row.caption = payload.caption
        if "location_name" in payload.model_fields_set:
            row.location_name = payload.location_name
        if "taken_at" in payload.model_fields_set:
            row.taken_at = _to_utc_naive(payload.taken_at)
        if "tags" in payload.model_fields_set:
            row.tags_json = payload.tags

        await self.db.commit()
        await self.db.refresh(row)
        return self._to_item(row)

    async def set_city_cover(self, user_id: int, photo_id: int) -> SetCityCoverResponse:
        """将指定照片设为所属城市照片墙封面，并同步更新城市足迹封面。"""
        row = await self._get_owned_photo(user_id, photo_id)

        other_stmt = select(CityPhotoWall).where(
            CityPhotoWall.user_id == user_id,
            CityPhotoWall.city == row.city,
            CityPhotoWall.is_city_cover == 1,
            CityPhotoWall.deleted_at.is_(None),
        )
        for other in (await self.db.execute(other_stmt)).scalars().all():
            other.is_city_cover = 0

        row.is_city_cover = 1

        if row.footprint_id is not None:
            fp = (
                await self.db.execute(
                    select(CityFootprint).where(
                        CityFootprint.id == row.footprint_id,
                        CityFootprint.user_id == user_id,
                        CityFootprint.deleted_at.is_(None),
                    )
                )
            ).scalar_one_or_none()
            if fp is not None:
                fp.cover_key = row.thumb_key

        await self.db.commit()
        return SetCityCoverResponse(
            city=row.city,
            cover_photo_id=row.id,
            cover_url=storage_client.build_public_url(row.thumb_key),
        )

    async def delete_photo(self, user_id: int, photo_id: int) -> DeletePhotoWallItemResponse:
        """软删除照片墙存档，若为城市封面则自动递补最新照片或置空。"""
        row = await self._get_owned_photo(user_id, photo_id)
        was_cover = row.is_city_cover == 1
        row.is_city_cover = 0
        row.deleted_at = _utcnow_naive()

        if was_cover:
            next_stmt = (
                select(CityPhotoWall)
                .where(
                    CityPhotoWall.user_id == user_id,
                    CityPhotoWall.city == row.city,
                    CityPhotoWall.id != row.id,
                    CityPhotoWall.deleted_at.is_(None),
                )
                .order_by(CityPhotoWall.taken_at.desc(), CityPhotoWall.id.desc())
                .limit(1)
            )
            replacement = (await self.db.execute(next_stmt)).scalar_one_or_none()
            if replacement is not None:
                replacement.is_city_cover = 1
            if row.footprint_id is not None:
                fp = (
                    await self.db.execute(
                        select(CityFootprint).where(
                            CityFootprint.id == row.footprint_id,
                            CityFootprint.user_id == user_id,
                            CityFootprint.deleted_at.is_(None),
                        )
                    )
                ).scalar_one_or_none()
                if fp is not None:
                    fp.cover_key = replacement.thumb_key if replacement is not None else None

        await self.db.commit()
        return DeletePhotoWallItemResponse(deleted_photo_id=row.id)

    async def _get_owned_photo(self, user_id: int, photo_id: int) -> CityPhotoWall:
        stmt = select(CityPhotoWall).where(
            CityPhotoWall.id == photo_id,
            CityPhotoWall.user_id == user_id,
            CityPhotoWall.deleted_at.is_(None),
        )
        row = (await self.db.execute(stmt)).scalar_one_or_none()
        if row is None:
            raise AppException(
                code=ErrorCode.PHOTO_WALL_ITEM_NOT_FOUND,
                message="城市照片墙存档记录不存在或已删除",
                http_status=404,
            )
        return row
