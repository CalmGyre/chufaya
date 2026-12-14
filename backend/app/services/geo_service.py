"""地理编码、EXIF GPS 逆地理编码与 POI 搜索服务（高德 Web Service + Redis 网格缓存 + 本地兜底）。"""

import asyncio
import json
import logging
from typing import Any

import httpx
from redis.asyncio import Redis

from app.core.config import settings
from app.schemas.geo import (
    BatchRegeoRequest,
    BatchRegeoResponse,
    PoiSearchItem,
    PoiSearchResponse,
    RegeoPointInput,
    RegeoResultItem,
)
from app.services.footprint_service import validate_china_coords
from app.utils.city_catalog import (
    find_city_in_catalog,
    find_nearest_catalog_city,
    list_catalog_cities,
)

logger = logging.getLogger(__name__)
REGEO_CACHE_TTL_SECONDS = 86400 * 7  # 7 天网格缓存


class GeoService:
    """高德逆地理编码 + 本地城市/地标兜底服务。"""

    def __init__(self, redis_client: Redis | None = None) -> None:
        self.redis = redis_client

    async def _regeo_single(
        self,
        point: RegeoPointInput,
        client: httpx.AsyncClient | None = None,
    ) -> RegeoResultItem:
        gcj_lng, gcj_lat = validate_china_coords(point.lng, point.lat, point.coord_type)
        # 约 100m 精度网格缓存键
        grid_key = f"geo:regeo:{gcj_lng:.3f}:{gcj_lat:.3f}"

        if self.redis is not None:
            try:
                cached = await self.redis.get(grid_key)
                if cached:
                    data = json.loads(cached)
                    return RegeoResultItem(
                        client_id=point.client_id,
                        lng=gcj_lng,
                        lat=gcj_lat,
                        province=data["province"],
                        city=data["city"],
                        district=data.get("district"),
                        location_name=data.get("location_name"),
                        formatted_address=data.get("formatted_address"),
                        adcode=data.get("adcode"),
                        source="cache",
                    )
            except Exception as exc:  # noqa: BLE001
                logger.debug("Regeo cache read failed: %s", type(exc).__name__)

        # 优先调用高德逆地理编码 API
        if settings.AMAP_WEB_KEY:
            amap_res = await self._fetch_amap_regeo(gcj_lng, gcj_lat, client=client)
            if amap_res is not None:
                item = RegeoResultItem(
                    client_id=point.client_id,
                    lng=gcj_lng,
                    lat=gcj_lat,
                    source="amap",
                    **amap_res,
                )
                await self._write_regeo_cache(grid_key, amap_res)
                return item

        # 本地兜底：匹配最近的内置城市
        nearest_city, dist_km = find_nearest_catalog_city(gcj_lng, gcj_lat)
        fallback_data = {
            "province": nearest_city.province,
            "city": nearest_city.city,
            "district": None,
            "location_name": nearest_city.spots[0].name if dist_km < 30 and nearest_city.spots else nearest_city.city,
            "formatted_address": f"{nearest_city.province}{nearest_city.city}",
            "adcode": nearest_city.adcode,
        }
        return RegeoResultItem(
            client_id=point.client_id,
            lng=gcj_lng,
            lat=gcj_lat,
            source="local",
            **fallback_data,
        )

    async def _write_regeo_cache(self, grid_key: str, data: dict[str, Any]) -> None:
        if self.redis is None:
            return
        try:
            await self.redis.set(grid_key, json.dumps(data, ensure_ascii=False), ex=REGEO_CACHE_TTL_SECONDS)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Regeo cache write failed: %s", type(exc).__name__)

    async def _fetch_amap_regeo(
        self,
        gcj_lng: float,
        gcj_lat: float,
        client: httpx.AsyncClient | None = None,
    ) -> dict[str, Any] | None:
        url = f"{settings.AMAP_API_BASE_URL.rstrip('/')}/geocode/regeo"
        try:
            params = {
                "key": settings.AMAP_WEB_KEY,
                "location": f"{gcj_lng:.6f},{gcj_lat:.6f}",
                "extensions": "all",
                "radius": 500,
            }
            if client is not None:
                resp = await client.get(url, params=params)
            else:
                async with httpx.AsyncClient(timeout=4.5, trust_env=False) as temp_client:
                    resp = await temp_client.get(url, params=params)
            resp.raise_for_status()
            body = resp.json()
            if body.get("status") != "1":
                return None
            regeocode = body.get("regeocode") or {}
            comp = regeocode.get("addressComponent") or {}
            province = str(comp.get("province") or "").strip()
            raw_city = comp.get("city")
            district = str(comp.get("district") or "").strip() or None
            if isinstance(raw_city, str) and raw_city.strip():
                city = raw_city.strip()
            elif province in ("北京市", "上海市", "天津市", "重庆市"):
                city = province
            else:
                city = district or province
            adcode = str(comp.get("adcode") or "").strip() or None
            pois = regeocode.get("pois") or []
            poi_name = str(pois[0].get("name") or "").strip() if pois and isinstance(pois[0], dict) else ""
            formatted = str(regeocode.get("formatted_address") or "").strip() or None
            if not province or not city:
                return None
            return {
                "province": province,
                "city": city,
                "district": district,
                "location_name": poi_name or district or city,
                "formatted_address": formatted,
                "adcode": adcode,
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("AMap regeo failed (%s)", type(exc).__name__)
            return None

    async def batch_regeo(self, payload: BatchRegeoRequest) -> BatchRegeoResponse:
        sem = asyncio.Semaphore(8)
        async with httpx.AsyncClient(timeout=4.5, trust_env=False) as client:
            async def _run(pt: RegeoPointInput) -> RegeoResultItem:
                async with sem:
                    return await self._regeo_single(pt, client=client)

            items = list(await asyncio.gather(*(_run(p) for p in payload.points)))
        return BatchRegeoResponse(items=items)

    async def search_poi(
        self,
        *,
        keyword: str,
        city: str | None = None,
        limit: int = 10,
    ) -> PoiSearchResponse:
        kw = keyword.strip()
        if settings.AMAP_WEB_KEY and kw:
            url = f"{settings.AMAP_API_BASE_URL.rstrip('/')}/place/text"
            try:
                async with httpx.AsyncClient(timeout=4.5, trust_env=False) as client:
                    params: dict[str, Any] = {
                        "key": settings.AMAP_WEB_KEY,
                        "keywords": kw,
                        "offset": limit,
                        "page": 1,
                    }
                    if city and city.strip():
                        params["city"] = city.strip()
                    resp = await client.get(url, params=params)
                    resp.raise_for_status()
                    body = resp.json()
                    if body.get("status") == "1" and body.get("pois"):
                        items: list[PoiSearchItem] = []
                        for p in body["pois"][:limit]:
                            loc = str(p.get("location") or "").split(",")
                            if len(loc) != 2:
                                continue
                            try:
                                p_lng, p_lat = float(loc[0]), float(loc[1])
                            except ValueError:
                                continue
                            items.append(
                                PoiSearchItem(
                                    poi_id=str(p.get("id") or ""),
                                    name=str(p.get("name") or ""),
                                    province=str(p.get("pname") or ""),
                                    city=str(p.get("cityname") or p.get("pname") or ""),
                                    district=str(p.get("adname") or "") or None,
                                    address=str(p.get("address") or "") or None,
                                    lng=p_lng,
                                    lat=p_lat,
                                    category=str(p.get("type") or "") or None,
                                )
                            )
                        if items:
                            return PoiSearchResponse(source="amap", items=items)
            except Exception as exc:  # noqa: BLE001
                logger.warning("AMap POI search failed (%s)", type(exc).__name__)

        # 本地知识库兜底搜索
        results: list[PoiSearchItem] = []
        target_city = find_city_in_catalog(city) if city else None
        cities = (target_city,) if target_city is not None else list_catalog_cities()
        for c in cities:
            for idx, spot in enumerate(c.spots):
                if kw in spot.name or kw in c.city or kw in spot.description:
                    results.append(
                        PoiSearchItem(
                            poi_id=f"local_{c.adcode}_{idx}",
                            name=spot.name,
                            province=c.province,
                            city=c.city,
                            district=None,
                            address=f"{c.province}{c.city}{spot.name}",
                            lng=c.lng,
                            lat=c.lat,
                            category=spot.category,
                        )
                    )
                    if len(results) >= limit:
                        break
            if len(results) >= limit:
                break
        return PoiSearchResponse(source="local", items=results)
