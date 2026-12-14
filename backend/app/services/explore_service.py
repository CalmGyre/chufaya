"""城市探索与天气智能推荐业务服务层（高德天气 API + Redis 缓存 + 天气感知打分引擎）。"""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Any

import httpx
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppException, ErrorCode
from app.models.city_footprint import CityFootprint
from app.models.city_photo_wall import CityPhotoWall
from app.models.travel_guide import TravelGuide
from app.schemas.common import CN_TIMEZONE
from app.schemas.explore import (
    CityWeatherInfo,
    ExploreCityCard,
    ExploreCityDetailResponse,
    ExploreCityListResponse,
    ExploreSpotItem,
    SmartRecommendationResponse,
    WeatherCityRecommendation,
    WeatherForecastDay,
)
from app.utils.city_catalog import (
    CityCatalogItem,
    SpotInfo,
    calc_city_distance_km,
    find_city_in_catalog,
    list_catalog_cities,
)

logger = logging.getLogger(__name__)

WEATHER_CACHE_TTL_SECONDS = 1800  # 30 分钟（针对高德 / Open-Meteo 实时天气）
WEATHER_FALLBACK_CACHE_TTL_SECONDS = 60  # 兜底数据短缓存，防止上游短暂抖动长时间污染缓存
WEATHER_CACHE_PREFIX = "explore:weather:v2"
WEATHER_CONCURRENCY_LIMIT = 12
LIVE_DATA_SOURCES = frozenset({"amap", "qweather", "open-meteo"})


_PREFERENCE_LABELS: dict[str, str] = {
    "scenery": "自然风光",
    "food": "地道美食",
    "culture": "人文古迹",
    "family": "亲子休闲",
    "leisure": "慢游放松",
    "indoor": "室内展馆",
}


def _preference_label(preference: str) -> str:
    return _PREFERENCE_LABELS.get(preference, preference)


def _estimate_travel_hint(distance_km: float | None) -> str | None:
    if distance_km is None:
        return None
    if distance_km < 80:
        return "同城/近郊 · 约 1h"
    if distance_km <= 450:
        hours = max(1.0, round(distance_km / 220, 1))
        return f"高铁约 {hours:g}h（{round(distance_km)}km）"
    if distance_km <= 850:
        hours = round(distance_km / 230, 1)
        return f"高铁约 {hours:g}h / 飞行 1.5h"
    flight_h = round(max(1.5, distance_km / 750 + 0.5), 1)
    return f"直飞约 {flight_h:g}h（{round(distance_km)}km）"


def _compute_forecast_suitability_score(weather: CityWeatherInfo) -> int:
    """结合未来 3 天预报评估周末/近期出行天气适宜度。"""
    if not weather.forecast:
        return weather.travel_suitability_score
    scores: list[int] = []
    for day in weather.forecast[:3]:
        avg_temp = round((day.temp_min_c + day.temp_max_c) / 2)
        _, _, day_score, _, _, _, _ = _analyze_weather_metrics(day.day_weather, avg_temp, weather.humidity)
        scores.append(day_score)
    return round(sum(scores) / len(scores))

_WMO_WEATHER_CODE_MAP: dict[int, str] = {
    0: "晴",
    1: "晴",
    2: "多云",
    3: "阴",
    45: "雾",
    48: "雾",
    51: "小雨",
    53: "小雨",
    55: "中雨",
    56: "冻雨",
    57: "冻雨",
    61: "小雨",
    63: "中雨",
    65: "大雨",
    66: "冻雨",
    67: "冻雨",
    71: "小雪",
    73: "中雪",
    75: "大雪",
    77: "小雪",
    80: "阵雨",
    81: "中雨",
    82: "暴雨",
    85: "阵雪",
    86: "大雪",
    95: "雷阵雨",
    96: "雷阵雨伴冰雹",
    99: "雷阵雨伴冰雹",
}


def _wmo_code_to_cn_weather(code: Any, default: str = "多云") -> str:
    """将 WMO 天气编码映射为中文天气描述。"""
    parsed = _safe_int(code, -1)
    return _WMO_WEATHER_CODE_MAP.get(parsed, default)


def _degrees_to_wind_direction(degrees: Any, default: str = "微风") -> str:
    """将风向角度（0~360°）映射为中文八方位风向。"""
    if degrees is None or isinstance(degrees, (list, dict, bool)):
        return default
    try:
        deg = float(degrees) % 360.0
    except (ValueError, TypeError):
        return default
    dirs = ("北", "东北", "东", "东南", "南", "西南", "西", "西北")
    return dirs[int((deg + 22.5) // 45) % 8]


def _kmh_to_wind_power(speed_kmh: Any, default: str = "≤3") -> str:
    """将风速（km/h）换算为蒲福风力等级。"""
    if speed_kmh is None or isinstance(speed_kmh, (list, dict, bool)):
        return default
    try:
        kmh = float(speed_kmh)
    except (ValueError, TypeError):
        return default
    if kmh < 20:
        return "≤3"
    if kmh < 29:
        return "4"
    if kmh < 39:
        return "5"
    if kmh < 50:
        return "6"
    if kmh < 62:
        return "7"
    if kmh < 75:
        return "8"
    return "≥9"


def _parse_open_meteo_entry(
    city_item: CityCatalogItem,
    entry: dict[str, Any],
    now_cn: datetime,
) -> dict[str, Any] | None:
    """解析单个 Open-Meteo 城市天气响应为统一实时天气字典。"""
    current = entry.get("current")
    if not isinstance(current, dict) or current.get("temperature_2m") is None:
        return None

    weather_text = _wmo_code_to_cn_weather(current.get("weather_code"), city_item.default_weather)
    temp_c = round(float(current["temperature_2m"]))
    humidity = _safe_int(current.get("relative_humidity_2m"), city_item.default_humidity)
    wind_dir = _degrees_to_wind_direction(current.get("wind_direction_10m"), city_item.default_wind_dir)
    wind_power = _kmh_to_wind_power(current.get("wind_speed_10m"), city_item.default_wind_power)

    raw_time = str(current.get("time") or "").strip()
    report_time = (
        raw_time.replace("T", " ")
        if raw_time
        else now_cn.strftime("%Y-%m-%d %H:%M")
    )

    forecast: list[WeatherForecastDay] = []
    daily = entry.get("daily")
    if isinstance(daily, dict):
        dates = daily.get("time") or []
        codes = daily.get("weather_code") or []
        max_temps = daily.get("temperature_2m_max") or []
        min_temps = daily.get("temperature_2m_min") or []
        for idx in range(min(3, len(dates))):
            day_w = _wmo_code_to_cn_weather(
                codes[idx] if idx < len(codes) else None,
                weather_text,
            )
            t_min = (
                round(float(min_temps[idx]))
                if idx < len(min_temps) and min_temps[idx] is not None
                else temp_c - 4
            )
            t_max = (
                round(float(max_temps[idx]))
                if idx < len(max_temps) and max_temps[idx] is not None
                else temp_c + 4
            )
            forecast.append(
                WeatherForecastDay(
                    date=str(dates[idx]),
                    day_weather=day_w,
                    night_weather=day_w,
                    temp_min_c=min(t_min, t_max),
                    temp_max_c=max(t_min, t_max),
                )
            )

    return {
        "weather": weather_text,
        "temp_c": temp_c,
        "humidity": humidity,
        "wind_dir": wind_dir,
        "wind_power": wind_power,
        "report_time": report_time,
        "forecast": forecast or _build_default_forecast(city_item, now_cn),
    }

_shared_http_client: httpx.AsyncClient | None = None
_shared_http_loop_id: int | None = None
_domestic_http_client: httpx.AsyncClient | None = None
_domestic_http_loop_id: int | None = None


def _get_http_client() -> httpx.AsyncClient:
    """获取复用连接池的异步 HTTP 客户端（用于 Open-Meteo 等海外服务，保留系统代理配置）。"""
    global _shared_http_client, _shared_http_loop_id
    try:
        current_loop_id = id(asyncio.get_running_loop())
    except RuntimeError:
        current_loop_id = None

    if (
        _shared_http_client is None
        or _shared_http_client.is_closed
        or (current_loop_id is not None and _shared_http_loop_id != current_loop_id)
    ):
        _shared_http_client = httpx.AsyncClient(
            timeout=5.0,
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
        _shared_http_loop_id = current_loop_id
    return _shared_http_client


def _get_domestic_http_client() -> httpx.AsyncClient:
    """国内高德/和风直连客户端（禁用系统代理避免本地代理拖慢或阻断国内气象 API）。"""
    global _domestic_http_client, _domestic_http_loop_id
    try:
        current_loop_id = id(asyncio.get_running_loop())
    except RuntimeError:
        current_loop_id = None

    if (
        _domestic_http_client is None
        or _domestic_http_client.is_closed
        or (current_loop_id is not None and _domestic_http_loop_id != current_loop_id)
    ):
        _domestic_http_client = httpx.AsyncClient(
            timeout=5.0,
            trust_env=False,
            limits=httpx.Limits(max_connections=30, max_keepalive_connections=15),
        )
        _domestic_http_loop_id = current_loop_id
    return _domestic_http_client


async def close_explore_http_client() -> None:
    """应用关闭时释放复用 HTTP 客户端资源。"""
    global _shared_http_client, _domestic_http_client
    if _shared_http_client is not None and not _shared_http_client.is_closed:
        await _shared_http_client.aclose()
    _shared_http_client = None
    if _domestic_http_client is not None and not _domestic_http_client.is_closed:
        await _domestic_http_client.aclose()
    _domestic_http_client = None


def _safe_int(value: Any, default: int) -> int:
    """安全解析第三方 API 数值字段（兼容空字符串、空列表或 None）。"""
    if value is None or isinstance(value, (list, dict, bool)):
        return default
    try:
        return int(float(str(value).strip()))
    except (ValueError, TypeError):
        return default


def _current_season(now: datetime) -> str:
    month = now.month
    if month in (3, 4, 5):
        return "spring"
    if month in (6, 7, 8):
        return "summer"
    if month in (9, 10, 11):
        return "autumn"
    return "winter"


def _classify_weather(weather_text: str) -> str:
    if any(k in weather_text for k in ("雪", "冰雹", "冻雨")):
        return "snowy"
    if any(k in weather_text for k in ("雨", "雷阵雨")):
        return "rainy"
    if any(k in weather_text for k in ("大风", "沙尘", "扬沙", "霾", "雾")):
        return "windy"
    if any(k in weather_text for k in ("多云", "阴")):
        return "cloudy"
    return "sunny"


def _analyze_weather_metrics(
    weather_text: str,
    temp_c: int,
    humidity: int,
) -> tuple[str, str, int, bool, bool, str, list[str]]:
    """根据天气现象、温度与湿度计算出行适宜度、穿衣建议与装备清单。"""
    category = _classify_weather(weather_text)
    score = 88
    umbrella_needed = category in ("rainy", "snowy")
    outdoor_suitable = True
    checklist: list[str] = ["身份证件", "充电宝"]

    if category == "rainy":
        score -= 28
        if "暴雨" in weather_text or "大雨" in weather_text:
            score -= 18
        outdoor_suitable = False
        checklist.extend(["折叠雨伞/雨衣", "防滑防水鞋"])
    elif category == "snowy":
        score -= 22
        outdoor_suitable = False
        checklist.extend(["防滑保暖靴", "保暖手套与围巾"])
    elif category == "windy":
        score -= 16
        outdoor_suitable = False
        checklist.extend(["防风外套", "防护口罩"])
    elif category == "sunny":
        score += 6
        checklist.append("晴雨伞/防晒用品")

    if temp_c >= 35:
        comfort = "炎热酷暑"
        score -= 22
        outdoor_suitable = False
        dressing = "短袖速干衣物，避开正午暴晒，及时补水防中暑。"
        checklist.extend(["高倍防晒霜", "便携水杯/遮阳帽"])
    elif temp_c >= 28:
        comfort = "偏热"
        score -= 6
        dressing = "轻薄透气夏装，户外游玩注意防晒与补水。"
        checklist.append("防晒霜")
    elif temp_c >= 16:
        comfort = "舒适"
        score += 5
        dressing = "长袖 T 恤或薄外套，早晚微凉方便增减。"
    elif temp_c >= 8:
        comfort = "较凉爽"
        dressing = "针织衫配风衣或薄夹克，体感清爽适合暴走。"
    elif temp_c >= 0:
        comfort = "偏冷"
        score -= 8
        dressing = "毛衣叠穿羽绒服或厚大衣，注意早晚保暖。"
        checklist.append("围巾/暖宝宝")
    else:
        comfort = "寒冷"
        score -= 16
        outdoor_suitable = False
        dressing = "加厚羽绒服、保暖内衣与防风帽子，手机注意低温保护。"
        checklist.extend(["暖宝宝", "防滑保暖鞋"])

    if humidity >= 85 and category != "rainy":
        score -= 4

    final_score = max(15, min(100, score))
    return category, comfort, final_score, umbrella_needed, outdoor_suitable, dressing, checklist


def _build_default_forecast(city: CityCatalogItem, now: datetime) -> list[WeatherForecastDay]:
    base_temp = city.default_temp_c
    result: list[WeatherForecastDay] = []
    for offset in range(3):
        day_dt = now + timedelta(days=offset)
        day_weather = city.default_weather if offset == 0 else ("多云" if offset == 1 else "晴")
        result.append(
            WeatherForecastDay(
                date=day_dt.date().isoformat(),
                day_weather=day_weather,
                night_weather="多云" if day_weather == "晴" else day_weather,
                temp_min_c=base_temp - 5 + offset,
                temp_max_c=base_temp + 4 + offset,
            )
        )
    return result


def _score_spot_for_weather(
    spot: SpotInfo,
    weather: CityWeatherInfo,
    preference: str | None,
) -> tuple[int, str]:
    """根据实时天气与用户偏好对单个景点打分并生成推荐理由。"""
    score = 70
    reasons: list[str] = []

    if not weather.outdoor_suitable:
        if spot.indoor:
            score += 24
            reasons.append(f"当前{weather.weather}（{weather.temperature_c}°C），全室内体验不受天气影响")
        else:
            score -= 18
            reasons.append(f"当前{weather.weather}，户外游览建议做好防护或改至晴好时段")
    else:
        if not spot.indoor:
            score += 18
            reasons.append(f"当前{weather.weather}且体感{weather.comfort_level}，非常适合户外打卡")
        else:
            score += 6
            reasons.append("室内场馆体验舒适，可作为午后休整串联点")

    if preference:
        if preference == "indoor" and spot.indoor:
            score += 18
            reasons.append("契合你的室内游览偏好")
        elif preference == spot.category:
            score += 18
            reasons.append(f"精准匹配你的「{_preference_label(preference)}」兴趣标签")

    final_score = max(20, min(100, score))
    return final_score, "；".join(reasons)


class ExploreService:
    """城市探索与天气智能推荐服务。"""

    def __init__(self, db: AsyncSession, redis_client: Redis | None = None) -> None:
        self.db = db
        self.redis = redis_client

    async def _load_user_city_status(
        self,
        user_id: int | None,
    ) -> tuple[dict[str, CityFootprint], dict[str, CityFootprint], dict[str, int]]:
        if user_id is None:
            return {}, {}, {}
        fp_stmt = select(CityFootprint).where(
            CityFootprint.user_id == user_id,
            CityFootprint.deleted_at.is_(None),
        )
        visited: dict[str, CityFootprint] = {}
        wishlist: dict[str, CityFootprint] = {}
        for fp in (await self.db.execute(fp_stmt)).scalars().all():
            if fp.footprint_type == "wishlist":
                wishlist[fp.city] = fp
            else:
                visited[fp.city] = fp

        photo_stmt = (
            select(CityPhotoWall.city, func.count(CityPhotoWall.id))
            .where(CityPhotoWall.user_id == user_id, CityPhotoWall.deleted_at.is_(None))
            .group_by(CityPhotoWall.city)
        )
        photo_counts = {row[0]: int(row[1]) for row in (await self.db.execute(photo_stmt)).all()}
        return visited, wishlist, photo_counts

    def _to_city_card(
        self,
        item: CityCatalogItem,
        footprints: dict[str, CityFootprint],
        wishlist: dict[str, CityFootprint],
        photo_counts: dict[str, int],
        origin_item: CityCatalogItem | None = None,
    ) -> ExploreCityCard:
        fp = footprints.get(item.city)
        dist = (
            calc_city_distance_km(origin_item.lng, origin_item.lat, item.lng, item.lat)
            if origin_item is not None and origin_item.city != item.city
            else None
        )
        return ExploreCityCard(
            province=item.province,
            city=item.city,
            adcode=item.adcode,
            center_lng=item.lng,
            center_lat=item.lat,
            intro=item.intro,
            best_seasons=list(item.best_seasons),
            recommended_days=item.recommended_days,
            tags=list(item.tags),
            foods=list(item.foods),
            is_lit=fp is not None,
            is_wishlist=item.city in wishlist,
            visit_count=fp.visit_count if fp is not None else 0,
            photo_count=photo_counts.get(item.city, 0),
            distance_km=dist,
            travel_time_hint=_estimate_travel_hint(dist),
        )

    async def _fetch_qweather_weather(self, city_item: CityCatalogItem) -> dict[str, Any] | None:
        """可选：调用和风天气 API（仅在配置 QWEATHER_API_KEY 时启用）。"""
        if not settings.QWEATHER_API_KEY:
            return None
        host = settings.QWEATHER_API_HOST.strip().rstrip("/")
        if host and not host.startswith(("http://", "https://")):
            host = f"https://{host}"
        location = f"{city_item.lng:.2f},{city_item.lat:.2f}"
        qw_headers = {"X-QW-Api-Key": settings.QWEATHER_API_KEY}
        client = _get_domestic_http_client()
        try:
            now_resp, fc_result = await asyncio.gather(
                client.get(
                    f"{host}/v7/weather/now",
                    params={"location": location},
                    headers=qw_headers,
                ),
                client.get(
                    f"{host}/v7/weather/3d",
                    params={"location": location},
                    headers=qw_headers,
                ),
                return_exceptions=True,
            )
            if isinstance(now_resp, BaseException):
                raise now_resp
            now_resp.raise_for_status()
            now_json = now_resp.json()
            if now_json.get("code") != "200" or not isinstance(now_json.get("now"), dict):
                return None
            now_d = now_json["now"]
            now_cn = datetime.now(CN_TIMEZONE)
            forecast: list[WeatherForecastDay] = []
            if not isinstance(fc_result, BaseException):
                try:
                    fc_result.raise_for_status()
                    fc_json = fc_result.json()
                    if fc_json.get("code") == "200":
                        for d in (fc_json.get("daily") or [])[:3]:
                            forecast.append(
                                WeatherForecastDay(
                                    date=str(d.get("fxDate") or ""),
                                    day_weather=str(d.get("textDay") or now_d.get("text") or "晴"),
                                    night_weather=str(d.get("textNight") or d.get("textDay") or "晴"),
                                    temp_min_c=_safe_int(d.get("tempMin"), city_item.default_temp_c - 4),
                                    temp_max_c=_safe_int(d.get("tempMax"), city_item.default_temp_c + 4),
                                )
                            )
                except Exception as exc:  # noqa: BLE001
                    logger.debug("QWeather 3d forecast skipped: %s", type(exc).__name__)

            return {
                "weather": str(now_d.get("text") or city_item.default_weather),
                "temp_c": _safe_int(now_d.get("temp"), city_item.default_temp_c),
                "humidity": _safe_int(now_d.get("humidity"), city_item.default_humidity),
                "wind_dir": str(now_d.get("windDir") or city_item.default_wind_dir),
                "wind_power": str(now_d.get("windScale") or city_item.default_wind_power),
                "report_time": str(now_d.get("obsTime") or now_cn.isoformat(timespec="seconds"))[:19].replace("T", " "),
                "forecast": forecast or _build_default_forecast(city_item, now_cn),
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("QWeather API call failed (%s)", type(exc).__name__)
            return None

    async def _fetch_amap_weather(self, city_item: CityCatalogItem) -> dict[str, Any] | None:
        """调用高德 Web Service 天气接口（仅在配置 AMAP_WEB_KEY 时启用）。"""
        if not settings.AMAP_WEB_KEY:
            return None

        url = f"{settings.AMAP_API_BASE_URL.rstrip('/')}/weather/weatherInfo"
        client = _get_domestic_http_client()
        try:
            live_resp, fc_result = await asyncio.gather(
                client.get(
                    url,
                    params={
                        "key": settings.AMAP_WEB_KEY,
                        "city": city_item.adcode,
                        "extensions": "base",
                    },
                ),
                client.get(
                    url,
                    params={
                        "key": settings.AMAP_WEB_KEY,
                        "city": city_item.adcode,
                        "extensions": "all",
                    },
                ),
                return_exceptions=True,
            )
            if isinstance(live_resp, BaseException):
                raise live_resp
            live_resp.raise_for_status()
            live_json = live_resp.json()
            lives = live_json.get("lives") or []
            if live_json.get("status") != "1" or not lives:
                return None
            live = lives[0]

            casts: list[dict[str, Any]] = []
            if not isinstance(fc_result, BaseException):
                try:
                    fc_result.raise_for_status()
                    fc_json = fc_result.json()
                    forecasts = fc_json.get("forecasts") or []
                    if fc_json.get("status") == "1" and forecasts:
                        casts = forecasts[0].get("casts") or []
                except Exception:  # noqa: BLE001
                    casts = []

            return {"live": live, "casts": casts}
        except httpx.HTTPStatusError as exc:
            # 严禁记录完整异常文本，避免查询串中的 AMAP_WEB_KEY 泄露至日志
            logger.warning(
                "AMap weather API returned HTTP %s for %s",
                exc.response.status_code,
                city_item.city,
            )
            return None
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "AMap weather API call failed for %s (%s)",
                city_item.city,
                type(exc).__name__,
            )
            return None

    async def _fetch_open_meteo_weather(self, city_item: CityCatalogItem) -> dict[str, Any] | None:
        """调用 Open-Meteo 免费实时气象接口（零 Key 获取真实实时气温、天气与 3 日预报）。"""
        if not settings.OPEN_METEO_ENABLED:
            return None
        batch = await self._fetch_open_meteo_batch([city_item])
        return batch.get(city_item.adcode)

    async def _fetch_open_meteo_batch(
        self,
        city_items: list[CityCatalogItem],
    ) -> dict[str, dict[str, Any]]:
        """批量拉取多城 Open-Meteo 实时天气，显著降低全国推荐榜单冷启动延迟。"""
        if not settings.OPEN_METEO_ENABLED or not city_items:
            return {}

        client = _get_http_client()
        now_cn = datetime.now(CN_TIMEZONE)
        lat_str = ",".join(f"{item.lat:.4f}" for item in city_items)
        lng_str = ",".join(f"{item.lng:.4f}" for item in city_items)
        try:
            resp = await client.get(
                settings.OPEN_METEO_BASE_URL,
                params={
                    "latitude": lat_str,
                    "longitude": lng_str,
                    "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m,wind_direction_10m",
                    "daily": "weather_code,temperature_2m_max,temperature_2m_min",
                    "timezone": "Asia/Shanghai",
                    "forecast_days": "3",
                },
                timeout=8.0,
            )
            resp.raise_for_status()
            payload = resp.json()
            entries: list[dict[str, Any]]
            if isinstance(payload, list):
                entries = payload
            elif isinstance(payload, dict):
                entries = [payload]
            else:
                return {}

            parsed_map: dict[str, dict[str, Any]] = {}
            for item, entry in zip(city_items, entries, strict=False):
                if isinstance(entry, dict):
                    parsed = _parse_open_meteo_entry(item, entry, now_cn)
                    if parsed is not None:
                        parsed_map[item.adcode] = parsed
            return parsed_map
        except Exception as exc:  # noqa: BLE001
            logger.warning("Open-Meteo weather API batch call failed (%s)", type(exc).__name__)
            return {}

    def _build_weather_info(
        self,
        city_item: CityCatalogItem,
        *,
        weather_text: str,
        temp_c: int,
        humidity: int,
        wind_dir: str,
        wind_power: str,
        report_time: str,
        forecast: list[WeatherForecastDay],
        data_source: str,
    ) -> CityWeatherInfo:
        (
            category,
            comfort,
            score,
            umbrella_needed,
            outdoor_suitable,
            dressing,
            checklist,
        ) = _analyze_weather_metrics(weather_text, temp_c, humidity)

        return CityWeatherInfo(
            province=city_item.province,
            city=city_item.city,
            adcode=city_item.adcode,
            weather=weather_text,
            weather_category=category,
            temperature_c=temp_c,
            humidity=humidity,
            wind_direction=wind_dir,
            wind_power=wind_power,
            comfort_level=comfort,
            travel_suitability_score=score,
            umbrella_needed=umbrella_needed,
            outdoor_suitable=outdoor_suitable,
            dressing_advice=dressing,
            packing_checklist=checklist,
            data_source=data_source,
            report_time=report_time,
            forecast=forecast,
        )

    async def _read_cached_weather(self, city_item: CityCatalogItem) -> CityWeatherInfo | None:
        if self.redis is None:
            return None
        cache_key = f"{WEATHER_CACHE_PREFIX}:{city_item.adcode}"
        try:
            cached = await self.redis.get(cache_key)
            if cached:
                cached_obj = CityWeatherInfo.model_validate(json.loads(cached))
                return cached_obj.model_copy(update={"data_source": "cache"})
        except Exception as exc:  # noqa: BLE001
            logger.debug("Weather cache read failed for %s: %s", cache_key, exc)
        return None

    async def _write_cached_weather(self, city_item: CityCatalogItem, info: CityWeatherInfo) -> None:
        if self.redis is None:
            return
        cache_key = f"{WEATHER_CACHE_PREFIX}:{city_item.adcode}"
        cache_ttl = (
            WEATHER_CACHE_TTL_SECONDS
            if info.data_source in LIVE_DATA_SOURCES
            else WEATHER_FALLBACK_CACHE_TTL_SECONDS
        )
        try:
            await self.redis.set(
                cache_key,
                json.dumps(info.model_dump(), ensure_ascii=False),
                ex=cache_ttl,
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Weather cache write failed for %s: %s", cache_key, type(exc).__name__)

    async def get_city_weather(
        self,
        city_name: str,
        *,
        force_refresh: bool = False,
    ) -> CityWeatherInfo:
        """获取指定城市实时天气与出行指数（优先 Redis 缓存 -> 高德天气 -> Open-Meteo 实时天气 -> 内置基线兜底）。"""
        city_item = find_city_in_catalog(city_name)
        if city_item is None:
            raise AppException(
                code=ErrorCode.EXPLORE_CITY_NOT_FOUND,
                message=f"暂未收录城市「{city_name}」的探索与天气画像",
                http_status=404,
            )

        if not force_refresh:
            cached_info = await self._read_cached_weather(city_item)
            if cached_info is not None:
                return cached_info

        now_cn = datetime.now(CN_TIMEZONE)
        amap_data = await self._fetch_amap_weather(city_item)

        if amap_data is not None:
            live = amap_data["live"]
            weather_text = str(live.get("weather") or city_item.default_weather)
            temp_c = _safe_int(live.get("temperature"), city_item.default_temp_c)
            humidity = _safe_int(live.get("humidity"), city_item.default_humidity)
            wind_dir = str(live.get("winddirection") or city_item.default_wind_dir)
            wind_power = str(live.get("windpower") or city_item.default_wind_power)
            report_time = str(live.get("reporttime") or now_cn.isoformat(timespec="seconds"))
            forecast = [
                WeatherForecastDay(
                    date=str(c.get("date", "")),
                    day_weather=str(c.get("dayweather") or weather_text),
                    night_weather=str(c.get("nightweather") or weather_text),
                    temp_min_c=_safe_int(c.get("nighttemp"), temp_c - 4),
                    temp_max_c=_safe_int(c.get("daytemp"), temp_c + 4),
                )
                for c in amap_data["casts"][:3]
            ] or _build_default_forecast(city_item, now_cn)
            data_source = "amap"
        else:
            qweather_data = await self._fetch_qweather_weather(city_item)
            if qweather_data is not None:
                weather_text = qweather_data["weather"]
                temp_c = qweather_data["temp_c"]
                humidity = qweather_data["humidity"]
                wind_dir = qweather_data["wind_dir"]
                wind_power = qweather_data["wind_power"]
                report_time = qweather_data["report_time"]
                forecast = qweather_data["forecast"]
                data_source = "qweather"
            else:
                open_meteo_data = await self._fetch_open_meteo_weather(city_item)
                if open_meteo_data is not None:
                    weather_text = open_meteo_data["weather"]
                    temp_c = open_meteo_data["temp_c"]
                    humidity = open_meteo_data["humidity"]
                    wind_dir = open_meteo_data["wind_dir"]
                    wind_power = open_meteo_data["wind_power"]
                    report_time = open_meteo_data["report_time"]
                    forecast = open_meteo_data["forecast"]
                    data_source = "open-meteo"
                else:
                    weather_text = city_item.default_weather
                    temp_c = city_item.default_temp_c
                    humidity = city_item.default_humidity
                    wind_dir = city_item.default_wind_dir
                    wind_power = city_item.default_wind_power
                    report_time = now_cn.isoformat(timespec="seconds")
                    forecast = _build_default_forecast(city_item, now_cn)
                    data_source = "fallback"

        info = self._build_weather_info(
            city_item,
            weather_text=weather_text,
            temp_c=temp_c,
            humidity=humidity,
            wind_dir=wind_dir,
            wind_power=wind_power,
            report_time=report_time,
            forecast=forecast,
            data_source=data_source,
        )
        await self._write_cached_weather(city_item, info)
        return info

    async def list_explore_cities(
        self,
        user_id: int | None,
        *,
        province: str | None = None,
        tag: str | None = None,
        season: str | None = None,
        q: str | None = None,
        only_unvisited: bool = False,
        only_wishlist: bool = False,
        origin_city: str | None = None,
    ) -> ExploreCityListResponse:
        """获取国内探索城市列表（支持游客免登录；登录后融合足迹/心愿单状态与出发地距离）。"""
        footprints, wishlist, photo_counts = await self._load_user_city_status(user_id)
        origin_item = find_city_in_catalog(origin_city) if origin_city else None
        cards: list[ExploreCityCard] = []

        for item in list_catalog_cities():
            if province and province.strip() and item.province != province.strip():
                continue
            if tag and tag.strip():
                normalized_tag = tag.strip()
                if normalized_tag == "indoor":
                    if not any(s.indoor for s in item.spots):
                        continue
                elif normalized_tag not in item.tags:
                    continue
            if season and season.strip() and season.strip() not in item.best_seasons:
                continue
            if q and q.strip():
                kw = q.strip()
                spot_names = [s.name for s in item.spots]
                haystack = " ".join([item.province, item.city, item.intro, *item.aliases, *item.foods, *spot_names])
                if kw not in haystack:
                    continue
            if only_unvisited and item.city in footprints:
                continue
            if only_wishlist and item.city not in wishlist:
                continue
            cards.append(self._to_city_card(item, footprints, wishlist, photo_counts, origin_item))

        return ExploreCityListResponse(total=len(cards), items=cards)

    async def get_city_detail(self, user_id: int | None, city_name: str) -> ExploreCityDetailResponse:
        """获取单个探索城市聚合详情（支持游客免登录查看）。"""
        city_item = find_city_in_catalog(city_name)
        if city_item is None:
            raise AppException(
                code=ErrorCode.EXPLORE_CITY_NOT_FOUND,
                message=f"未找到探索城市「{city_name}」",
                http_status=404,
            )

        footprints, wishlist, photo_counts = await self._load_user_city_status(user_id)
        guide_count = 0
        if user_id is not None:
            guide_count_stmt = select(func.count(TravelGuide.id)).where(
                TravelGuide.user_id == user_id,
                TravelGuide.city == city_item.city,
                TravelGuide.deleted_at.is_(None),
            )
            guide_count = int((await self.db.execute(guide_count_stmt)).scalar_one() or 0)

        weather = await self.get_city_weather(city_item.city)
        scored_spots = self._rank_spots(city_item.spots, weather, preference=None)
        tips = self._build_city_travel_tips(city_item, weather)

        return ExploreCityDetailResponse(
            city_info=self._to_city_card(city_item, footprints, wishlist, photo_counts),
            guide_count=guide_count,
            weather=weather,
            spots=scored_spots,
            travel_tips=tips,
        )

    def _rank_spots(
        self,
        spots: tuple[SpotInfo, ...],
        weather: CityWeatherInfo,
        preference: str | None,
    ) -> list[ExploreSpotItem]:
        ranked: list[ExploreSpotItem] = []
        for spot in spots:
            score, reason = _score_spot_for_weather(spot, weather, preference)
            ranked.append(
                ExploreSpotItem(
                    name=spot.name,
                    category=spot.category,
                    indoor=spot.indoor,
                    duration_hours=spot.duration_hours,
                    description=spot.description,
                    tip=spot.tip,
                    match_score=score,
                    recommend_reason=reason,
                )
            )
        ranked.sort(key=lambda s: s.match_score or 0, reverse=True)
        return ranked

    def _build_city_travel_tips(
        self,
        city_item: CityCatalogItem,
        weather: CityWeatherInfo,
    ) -> list[str]:
        tips = [weather.dressing_advice]
        if weather.umbrella_needed:
            tips.append(f"{city_item.city}当前有降水/降雪（{weather.weather}），优先安排室内博物馆、茶社或骑楼美食街。")
        elif weather.outdoor_suitable:
            tips.append(f"{city_item.city}当前{weather.weather}（{weather.temperature_c}°C），非常适合户外风景打卡与城市漫步。")
        else:
            tips.append(f"{city_item.city}当前室外体感{weather.comfort_level}，建议交替安排室内外点位。")
        tips.append(f"建议游玩 {city_item.recommended_days} 天，不可错过的地道美食：{'、'.join(city_item.foods[:3])}。")
        return tips

    async def get_smart_recommendations(
        self,
        user_id: int | None,
        *,
        city: str | None = None,
        preference: str | None = None,
        exclude_visited: bool = False,
        origin_city: str | None = None,
        trip_scope: str | None = None,
        window: str = "now",
        limit: int = 6,
    ) -> SmartRecommendationResponse:
        """天气智能推荐：支持单城天气游玩方案、全国好天气榜、出发地周末圈、未来3天窗口与心愿单好天气预警。"""
        if city and city.strip():
            city_item = find_city_in_catalog(city)
            if city_item is None:
                raise AppException(
                    code=ErrorCode.EXPLORE_CITY_NOT_FOUND,
                    message=f"未找到探索城市「{city}」",
                    http_status=404,
                )
            weather = await self.get_city_weather(city_item.city)
            ranked_spots = self._rank_spots(city_item.spots, weather, preference=preference)
            tips = self._build_city_travel_tips(city_item, weather)
            return SmartRecommendationResponse(
                mode="city",
                preference=preference,
                window="weekend" if window == "weekend" else "now",
                city=city_item.city,
                province=city_item.province,
                weather=weather,
                recommended_spots=ranked_spots[:limit],
                recommended_foods=list(city_item.foods),
                travel_tips=tips,
                packing_checklist=weather.packing_checklist,
            )

        footprints, wishlist, _ = await self._load_user_city_status(user_id)
        origin_item = find_city_in_catalog(origin_city) if origin_city else None
        now_cn = datetime.now(CN_TIMEZONE)
        season = _current_season(now_cn)

        target_items: list[CityCatalogItem] = []
        for item in list_catalog_cities():
            if exclude_visited and item.city in footprints:
                continue
            if origin_item is not None and item.city == origin_item.city:
                continue
            if trip_scope == "weekend":
                if item.recommended_days > 3:
                    continue
                if origin_item is not None:
                    d_km = calc_city_distance_km(origin_item.lng, origin_item.lat, item.lng, item.lat)
                    if d_km > 850:
                        continue
            elif trip_scope == "short":
                if item.recommended_days > 4:
                    continue
            elif trip_scope == "long" and item.recommended_days < 4:
                continue
            target_items.append(item)

        weather_by_adcode: dict[str, CityWeatherInfo] = {}
        uncached_items: list[CityCatalogItem] = []
        for item in target_items:
            cached_info = await self._read_cached_weather(item)
            if cached_info is not None:
                weather_by_adcode[item.adcode] = cached_info
            else:
                uncached_items.append(item)

        if uncached_items:
            if not settings.AMAP_WEB_KEY and not settings.QWEATHER_API_KEY and settings.OPEN_METEO_ENABLED:
                batch_data = await self._fetch_open_meteo_batch(uncached_items)
                for item in uncached_items:
                    live = batch_data.get(item.adcode)
                    if live is not None:
                        info = self._build_weather_info(
                            item,
                            weather_text=live["weather"],
                            temp_c=live["temp_c"],
                            humidity=live["humidity"],
                            wind_dir=live["wind_dir"],
                            wind_power=live["wind_power"],
                            report_time=live["report_time"],
                            forecast=live["forecast"],
                            data_source="open-meteo",
                        )
                    else:
                        info = self._build_weather_info(
                            item,
                            weather_text=item.default_weather,
                            temp_c=item.default_temp_c,
                            humidity=item.default_humidity,
                            wind_dir=item.default_wind_dir,
                            wind_power=item.default_wind_power,
                            report_time=now_cn.isoformat(timespec="seconds"),
                            forecast=_build_default_forecast(item, now_cn),
                            data_source="fallback",
                        )
                    await self._write_cached_weather(item, info)
                    weather_by_adcode[item.adcode] = info
            else:
                semaphore = asyncio.Semaphore(WEATHER_CONCURRENCY_LIMIT)

                async def _load_weather_bounded(city_name: str) -> CityWeatherInfo:
                    async with semaphore:
                        return await self.get_city_weather(city_name)

                loaded = await asyncio.gather(
                    *(_load_weather_bounded(item.city) for item in uncached_items)
                )
                for item, info in zip(uncached_items, loaded, strict=True):
                    weather_by_adcode[item.adcode] = info

        weathers = [weather_by_adcode[item.adcode] for item in target_items]

        candidates: list[WeatherCityRecommendation] = []
        for item, weather in zip(target_items, weathers, strict=True):
            is_lit = item.city in footprints
            is_wish = item.city in wishlist
            reasons: list[str] = []

            base_weather_score = (
                _compute_forecast_suitability_score(weather)
                if window == "weekend"
                else weather.travel_suitability_score
            )
            score = int(base_weather_score * 0.55)

            wish_good = is_wish and base_weather_score >= 72
            if wish_good:
                score += 14
                reasons.append("⭐ 心愿单好天气预警：近期气候宜人，适合立刻出发！")

            if window == "weekend":
                reasons.append(f"未来 3 天出行综合指数 {base_weather_score} 分（当前 {weather.weather} {weather.temperature_c}°C）")
            elif weather.outdoor_suitable:
                reasons.append(f"当前{weather.weather} {weather.temperature_c}°C，体感{weather.comfort_level}")
            else:
                reasons.append(f"当前{weather.weather}，室内人文/美食体验同样丰富")

            dist_km: float | None = None
            travel_hint: str | None = None
            if origin_item is not None:
                dist_km = calc_city_distance_km(origin_item.lng, origin_item.lat, item.lng, item.lat)
                travel_hint = _estimate_travel_hint(dist_km)
                if dist_km <= 500:
                    score += 8
                    reasons.append(f"距{origin_item.city.replace('市', '')}仅 {round(dist_km)}km，周末说走就走")

            if season in item.best_seasons:
                score += 18
                reasons.append("正值当季最佳旅行时节")

            if preference:
                if preference == "indoor":
                    indoor_count = sum(1 for s in item.spots if s.indoor)
                    if indoor_count >= 2:
                        score += 18
                        reasons.append("拥有多个高口碑室内展馆与休闲空间")
                elif preference in item.tags:
                    score += 18
                    reasons.append(f"契合你的「{_preference_label(preference)}」出行偏好")

            if not is_lit and not wish_good:
                score += 6
                reasons.append("尚未点亮的新探索目的地")

            final_score = max(20, min(100, score))
            ranked_spots = self._rank_spots(item.spots, weather, preference=preference)
            candidates.append(
                WeatherCityRecommendation(
                    province=item.province,
                    city=item.city,
                    adcode=item.adcode,
                    center_lng=item.lng,
                    center_lat=item.lat,
                    match_score=final_score,
                    is_lit=is_lit,
                    is_wishlist=is_wish,
                    wishlist_good_weather=wish_good,
                    recommended_days=item.recommended_days,
                    distance_km=dist_km,
                    travel_time_hint=travel_hint,
                    tags=list(item.tags),
                    recommend_reasons=reasons,
                    weather=weather,
                    top_spots=ranked_spots[:2],
                )
            )

        candidates.sort(
            key=lambda c: (c.wishlist_good_weather, c.match_score, c.weather.travel_suitability_score),
            reverse=True,
        )
        return SmartRecommendationResponse(
            mode="national",
            preference=preference,
            origin_city=origin_item.city if origin_item else None,
            trip_scope=trip_scope if trip_scope in ("weekend", "short", "long") else None,
            window="weekend" if window == "weekend" else "now",
            recommended_cities=candidates[:limit],
        )
