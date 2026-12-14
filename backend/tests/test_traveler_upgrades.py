"""六大旅游爱好者体验升级全量后端自动化测试。"""

import importlib.util
from collections.abc import AsyncGenerator
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.deps import get_redis_client
from app.core.database import get_db
from app.main import create_app
from app.models.city_footprint import CityFootprint
from app.models.city_photo_wall import CityPhotoWall
from app.models.memory_node import MemoryNode
from app.models.travel_guide import TravelGuide
from app.models.trip import Trip
from app.models.user import User
from app.utils.city_catalog import list_catalog_cities
from app.utils.voice_guide import parse_voice_transcript
from tests.test_auth import FakeAsyncRedis


@pytest_asyncio.fixture
async def upg_db_factory() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        for table in (
            User.__table__,
            CityFootprint.__table__,
            CityPhotoWall.__table__,
            TravelGuide.__table__,
            Trip.__table__,
            MemoryNode.__table__,
        ):
            await conn.run_sync(lambda sync_conn, tbl=table: tbl.create(bind=sync_conn))

    factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    try:
        yield factory
    finally:
        await engine.dispose()


@pytest.fixture
def upg_app(upg_db_factory: async_sessionmaker[AsyncSession]) -> FastAPI:
    app = create_app()
    fake_redis = FakeAsyncRedis()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with upg_db_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_redis_client] = lambda: fake_redis
    return app


@pytest_asyncio.fixture
async def upg_client(upg_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    async with AsyncClient(transport=ASGITransport(app=upg_app), base_url="http://test") as client:
        yield client


async def _auth(client: AsyncClient, account: str) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"account": account, "password": "MyPassword123", "nickname": f"旅人_{account}"},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


@pytest.mark.asyncio
async def test_wishlist_thought_timeline_and_achievements(upg_client: AsyncClient) -> None:
    headers = await _auth(upg_client, "traveler_wish_01")

    # 1. 加入心愿单（大理）
    wish_resp = await upg_client.post(
        "/api/v1/footprints/wishlist",
        headers=headers,
        json={"province": "云南省", "city": "大理", "note": "想去洱海骑行看日出"},
    )
    assert wish_resp.status_code == 201
    wish_data = wish_resp.json()["data"]
    assert wish_data["is_newly_added"] is True
    assert wish_data["wishlist_count"] == 1
    assert wish_data["item"]["footprint_type"] == "wishlist"

    # 全局接口应将心愿单独立返回，不计入已点亮城市数
    global_resp = await upg_client.get("/api/v1/footprints/global", headers=headers)
    assert global_resp.status_code == 200
    g_data = global_resp.json()["data"]
    assert g_data["summary"]["city_count"] == 0
    assert g_data["summary"]["wishlist_count"] == 1
    assert len(g_data["wishlist_markers"]) == 1

    # 2. 将心愿单城市正式点亮（自动转正）
    light_resp = await upg_client.post(
        "/api/v1/footprints/cities/light",
        headers=headers,
        json={
            "province": "云南省",
            "city": "大理",
            "visited_date": "2025-05-01",
            "companion_type": "friends",
            "mood": "healing",
            "note": "第一次去大理，龙龛码头日出绝美",
        },
    )
    assert light_resp.status_code == 201
    l_data = light_resp.json()["data"]
    assert l_data["is_newly_lit"] is True
    assert l_data["converted_from_wishlist"] is True
    fp_id = l_data["footprint"]["footprint_id"]
    assert len(l_data["footprint"]["thought_logs"]) == 1

    # 3. 追加第二次重游感想，旧感想保留在时间轴中
    add_thought = await upg_client.post(
        f"/api/v1/footprints/cities/{fp_id}/thoughts",
        headers=headers,
        json={
            "visited_date": "2026-10-02",
            "companion_type": "couple",
            "mood": "happy",
            "content": "二刷大理，喜洲稻田一片金黄",
        },
    )
    assert add_thought.status_code == 201
    logs = add_thought.json()["data"]["thought_logs"]
    assert len(logs) == 2
    assert "二刷大理" in logs[0]["content"]
    assert "龙龛码头" in logs[1]["content"]

    # 4. 删除单条感想
    del_th = await upg_client.delete(
        f"/api/v1/footprints/cities/{fp_id}/thoughts/{logs[0]['id']}",
        headers=headers,
    )
    assert del_th.status_code == 200
    assert len(del_th.json()["data"]["thought_logs"]) == 1

    # 5. 查询旅行勋章墙
    ach_resp = await upg_client.get("/api/v1/footprints/achievements", headers=headers)
    assert ach_resp.status_code == 200
    ach_data = ach_resp.json()["data"]
    assert ach_data["total_count"] == 10
    assert ach_data["unlocked_count"] >= 1
    first_step = next(a for a in ach_data["achievements"] if a["code"] == "first_step")
    assert first_step["unlocked"] is True


@pytest.mark.asyncio
async def test_guest_explore_36_cities_origin_weekend_and_wishlist_alert(
    upg_client: AsyncClient,
) -> None:
    assert len(list_catalog_cities()) >= 36

    # 1. 游客免登录即可逛探索库和天气智能推荐
    guest_cities = await upg_client.get("/api/v1/explore/cities", params={"origin_city": "长沙"})
    assert guest_cities.status_code == 200
    assert guest_cities.json()["data"]["total"] >= 36

    with patch(
        "app.services.explore_service.ExploreService._fetch_open_meteo_batch",
        new_callable=AsyncMock,
        return_value={},
    ):
        guest_rec = await upg_client.get(
            "/api/v1/explore/recommendations",
            params={"origin_city": "长沙", "trip_scope": "weekend", "window": "weekend", "limit": 5},
        )
    assert guest_rec.status_code == 200
    rec_data = guest_rec.json()["data"]
    assert rec_data["window"] == "weekend"
    assert rec_data["origin_city"] == "长沙市"
    assert len(rec_data["recommended_cities"]) > 0
    assert rec_data["recommended_cities"][0]["distance_km"] is not None

    # 2. 登录后加入心愿单（大理默认晴 18°C），心愿单好天气预警自动置顶
    headers = await _auth(upg_client, "traveler_exp_01")
    await upg_client.post(
        "/api/v1/footprints/wishlist",
        headers=headers,
        json={"province": "云南省", "city": "大理"},
    )
    with patch(
        "app.services.explore_service.ExploreService._fetch_open_meteo_batch",
        new_callable=AsyncMock,
        return_value={},
    ):
        user_rec = await upg_client.get(
            "/api/v1/explore/recommendations",
            headers=headers,
            params={"limit": 5},
        )
    assert user_rec.status_code == 200
    top = user_rec.json()["data"]["recommended_cities"][0]
    assert top["city"] == "大理白族自治州"
    assert top["is_wishlist"] is True
    assert top["wishlist_good_weather"] is True


@pytest.mark.asyncio
async def test_geo_regeo_and_poi_local_fallback(upg_client: AsyncClient) -> None:
    headers = await _auth(upg_client, "traveler_geo_01")
    regeo_resp = await upg_client.post(
        "/api/v1/geo/regeo",
        headers=headers,
        json={
            "points": [
                {"client_id": "img_1", "lng": 112.93, "lat": 28.22, "coord_type": "wgs84"},
                {"client_id": "img_2", "lng": 100.22, "lat": 25.58, "coord_type": "gcj02"},
            ]
        },
    )
    assert regeo_resp.status_code == 200
    items = regeo_resp.json()["data"]["items"]
    assert len(items) == 2
    assert items[0]["city"] == "长沙市"
    assert items[1]["city"] == "大理白族自治州"

    poi_resp = await upg_client.get("/api/v1/geo/poi", headers=headers, params={"q": "洱海"})
    assert poi_resp.status_code == 200
    assert len(poi_resp.json()["data"]["items"]) >= 1


@pytest.mark.asyncio
async def test_guide_dedup_photos_and_public_share(upg_client: AsyncClient) -> None:
    # 1. 验证语音规则解析去重（避坑句不再在行程中整句重复）
    parsed = parse_voice_transcript(
        "第一天早上八点去大熊猫基地。晚上在奎星楼街吃老灶火锅。提醒大家一定提前预约门票。"
    )
    assert parsed.content.count("提醒大家一定提前预约门票") == 2  # 避坑区 + 语音原稿，不重复入行程

    # 2. 创建攻略并生成公开分享短码，验证免登录可读
    headers = await _auth(upg_client, "traveler_guide_01")
    create_resp = await upg_client.post(
        "/api/v1/guides",
        headers=headers,
        json={
            "title": "景德镇三日逛瓷指南",
            "city": "景德镇",
            "days": 3,
            "budget": 1200,
            "content": "## Day 1\n逛中国陶瓷博物馆与御窑博物馆",
            "status": "draft",
        },
    )
    assert create_resp.status_code == 201
    guide_id = create_resp.json()["data"]["id"]

    share_resp = await upg_client.post(f"/api/v1/guides/{guide_id}/share", headers=headers)
    assert share_resp.status_code == 200
    share_code = share_resp.json()["data"]["share_code"]
    assert share_resp.json()["data"]["status"] == "published"

    # 免登录读取分享链接
    public_resp = await upg_client.get(f"/api/v1/guides/shared/{share_code}")
    assert public_resp.status_code == 200
    assert public_resp.json()["data"]["title"] == "景德镇三日逛瓷指南"


@pytest.mark.asyncio
async def test_trip_timeline_and_auto_light_city(upg_client: AsyncClient) -> None:
    headers = await _auth(upg_client, "traveler_trip_01")

    # 创建跨城旅程
    trip_resp = await upg_client.post(
        "/api/v1/trips",
        headers=headers,
        json={
            "title": "2026 彩云之南环线",
            "status": "ongoing",
            "start_date": "2026-10-01",
            "cities": ["大理白族自治州", "丽江市"],
            "companion_type": "friends",
        },
    )
    assert trip_resp.status_code == 201
    trip_id = trip_resp.json()["data"]["id"]

    # Day 1 添加大理节点，Day 2 添加丽江节点（联动自动点亮两城）
    n1 = await upg_client.post(
        f"/api/v1/trips/{trip_id}/nodes",
        headers=headers,
        json={
            "record_date": "2026-10-01",
            "city": "大理",
            "location_name": "龙龛码头",
            "content": "清晨看苍山洱海日出",
            "mood": "amazed",
            "auto_light_city": True,
        },
    )
    assert n1.status_code == 201
    n2 = await upg_client.post(
        f"/api/v1/trips/{trip_id}/nodes",
        headers=headers,
        json={
            "record_date": "2026-10-02",
            "city": "丽江",
            "location_name": "白沙古镇",
            "content": "抬头看玉龙雪山喝手冲",
            "mood": "relaxed",
            "auto_light_city": True,
        },
    )
    assert n2.status_code == 201

    detail = await upg_client.get(f"/api/v1/trips/{trip_id}", headers=headers)
    assert detail.status_code == 200
    days = detail.json()["data"]["days"]
    assert len(days) == 2
    assert days[0]["day_index"] == 1
    assert days[1]["day_index"] == 2

    # 校验自动点亮了两座城市
    global_fp = await upg_client.get("/api/v1/footprints/global", headers=headers)
    assert global_fp.json()["data"]["summary"]["city_count"] == 2


def test_alembic_migration_0003_upgrade_and_downgrade() -> None:
    """验证 Migration 0001 -> 0002 -> 0003 在 SQLite 上完整升级与回滚。"""
    versions_dir = Path(__file__).resolve().parent.parent / "alembic" / "versions"
    engine = create_engine("sqlite:///:memory:")

    def _load(name: str):
        spec = importlib.util.spec_from_file_location(name, versions_dir / f"{name}.py")
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    m1 = _load("20261209_0001_create_users_table")
    m2 = _load("20261209_0002_create_business_modules_tables")
    m3 = _load("20261211_0003_traveler_experience_upgrade")

    with engine.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            m1.upgrade()
            m2.upgrade()
            m3.upgrade()

        inspector = inspect(conn)
        tables = set(inspector.get_table_names())
        assert {"trips", "memory_nodes", "city_footprints", "travel_guides"}.issubset(tables)
        fp_cols = {c["name"] for c in inspector.get_columns("city_footprints")}
        assert {"footprint_type", "thought_logs_json"}.issubset(fp_cols)
        guide_cols = {c["name"] for c in inspector.get_columns("travel_guides")}
        assert {"share_code", "photo_ids_json"}.issubset(guide_cols)

        with Operations.context(ctx):
            m3.downgrade()
        tables_after = set(inspect(conn).get_table_names())
        assert "trips" not in tables_after
        assert "memory_nodes" not in tables_after


def test_external_api_adapters_qweather_host_llm_unwrap_and_omni_asr() -> None:
    """验证和风域名规范化、LLM JSON 数组/代码块容错解包与多模态 ASR 模型识别。"""
    from app.core.config import Settings
    from app.services.guide_service import GuideService
    from app.utils.voice_guide import _parse_llm_json_object

    cfg = Settings(_env_file=None, QWEATHER_API_HOST="demo.re.qweatherapi.com/")
    assert cfg.QWEATHER_API_HOST == "https://demo.re.qweatherapi.com"

    # LLM 返回 Markdown 代码块包裹的单元素数组也能无损解包为 dict
    wrapped = '```json\n[{"title": "长沙两日游", "city": "长沙"}]\n```'
    parsed = _parse_llm_json_object(wrapped)
    assert parsed["title"] == "长沙两日游"
    assert parsed["city"] == "长沙"

    # 多模态语音模型识别与音频格式推断
    assert GuideService._is_multimodal_audio_model("qwen3.8-omni-flash") is True
    assert GuideService._is_multimodal_audio_model("FunAudioLLM/SenseVoiceSmall") is False
    assert GuideService._infer_audio_format("record.webm", "audio/webm;codecs=opus") == "webm"
    assert GuideService._infer_audio_format("voice", "audio/mpeg") == "mp3"


@pytest.mark.asyncio
async def test_trip_generate_guide_global_search_and_bug_regressions(
    upg_client: AsyncClient,
) -> None:
    # 1. 语音解析修复回归：排除“第一天”误判为 1 天，支持“人均两千”，排除“大概15天”误判预算
    parsed_multi = parse_voice_transcript(
        "第一天去故宫逛中轴线，第二天爬慕田峪长城，第三天去颐和园划船，人均两千五。"
    )
    assert parsed_multi.days == 3
    assert parsed_multi.budget == 2500

    parsed_no_budget = parse_voice_transcript("打算去大理慢游大概15天，每天发呆看苍山。")
    assert parsed_no_budget.days == 15
    assert parsed_no_budget.budget is None

    # 2. 游客全局搜索支持按景点/美食命中城市
    guest_search = await upg_client.get("/api/v1/search", params={"q": "洱海"})
    assert guest_search.status_code == 200
    assert any("大理" in c["city"] for c in guest_search.json()["data"]["cities"])

    # 3. 登录创建旅程 + 节点 -> 一键生成攻略 -> 全局搜索命中个人资产
    headers = await _auth(upg_client, "traveler_search_01")
    trip_resp = await upg_client.post(
        "/api/v1/trips",
        headers=headers,
        json={
            "title": "川西雪山秋日自驾",
            "status": "completed",
            "start_date": "2026-10-10",
            "end_date": "2026-10-12",
            "cities": ["成都市"],
            "companion_type": "friends",
        },
    )
    assert trip_resp.status_code == 201
    trip_id = trip_resp.json()["data"]["id"]

    await upg_client.post(
        f"/api/v1/trips/{trip_id}/nodes",
        headers=headers,
        json={
            "record_date": "2026-10-10",
            "province": "四川省",
            "city": "成都市",
            "location_name": "奎星楼街",
            "content": "出发前先吃一顿地道老灶火锅",
            "mood": "foodie",
            "auto_light_city": True,
        },
    )

    gen_resp = await upg_client.post(f"/api/v1/trips/{trip_id}/generate-guide", headers=headers)
    assert gen_resp.status_code == 201
    guide_data = gen_resp.json()["data"]
    assert "川西雪山秋日自驾" in guide_data["title"]
    assert "奎星楼街" in guide_data["content"]
    assert guide_data["status"] == "draft"

    user_search = await upg_client.get("/api/v1/search", headers=headers, params={"q": "川西"})
    assert user_search.status_code == 200
    sdata = user_search.json()["data"]
    assert len(sdata["trips"]) >= 1
    assert len(sdata["guides"]) >= 1

    # 4. 校验 DELETE /footprints/wishlist/{visited_id} 不能误删已点亮城市
    fp_list = await upg_client.get("/api/v1/footprints/global", headers=headers)
    visited_id = fp_list.json()["data"]["markers"][0]["footprint_id"]
    wrong_del = await upg_client.delete(f"/api/v1/footprints/wishlist/{visited_id}", headers=headers)
    assert wrong_del.status_code == 404


