"""足迹地图点亮、城市旅行照片墙存档、旅游攻略与语音写攻略、城市探索与天气智能推荐自动化测试。"""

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
from app.core.exceptions import ErrorCode
from app.main import create_app
from app.models.city_footprint import CityFootprint
from app.models.city_photo_wall import CityPhotoWall
from app.models.travel_guide import TravelGuide
from app.models.user import User
from tests.test_auth import FakeAsyncRedis


@pytest_asyncio.fixture
async def biz_db_factory() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        for table in (
            User.__table__,
            CityFootprint.__table__,
            CityPhotoWall.__table__,
            TravelGuide.__table__,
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
def biz_redis() -> FakeAsyncRedis:
    return FakeAsyncRedis()


@pytest.fixture
def biz_app(
    biz_db_factory: async_sessionmaker[AsyncSession],
    biz_redis: FakeAsyncRedis,
) -> FastAPI:
    app = create_app()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with biz_db_factory() as session:
            yield session

    def override_get_redis() -> FakeAsyncRedis:
        return biz_redis

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_redis_client] = override_get_redis
    return app


@pytest_asyncio.fixture
async def biz_client(biz_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    async with AsyncClient(
        transport=ASGITransport(app=biz_app),
        base_url="http://test",
    ) as client:
        yield client


async def _register_and_auth_headers(client: AsyncClient, account: str) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"account": account, "password": "MyPassword123", "nickname": f"用户_{account}"},
    )
    assert resp.status_code == 201
    token = resp.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ==================== 1. 足迹地图点亮业务测试 ====================


@pytest.mark.asyncio
async def test_light_city_first_time_and_revisit_increments_count(biz_client: AsyncClient) -> None:
    headers = await _register_and_auth_headers(biz_client, "fp_user_01")

    first = await biz_client.post(
        "/api/v1/footprints/cities/light",
        headers=headers,
        json={
            "province": "四川省",
            "city": "成都",
            "visited_date": "2026-10-05",
            "note": "第一次来吃火锅！",
        },
    )
    assert first.status_code == 201
    body1 = first.json()
    assert body1["code"] == 0
    data1 = body1["data"]
    assert data1["is_newly_lit"] is True
    assert data1["footprint"]["city"] == "成都市"
    assert data1["footprint"]["adcode"] == "510100"
    assert data1["footprint"]["visit_count"] == 1
    assert data1["footprint"]["first_visited_date"] == "2026-10-05"
    assert data1["summary"]["province_count"] == 1
    assert data1["summary"]["city_count"] == 1
    assert data1["summary"]["province_coverage_rate"] == round(1 / 34, 4)

    # 再次点亮同一城市：visit_count 累加，早于首次的日期会自动更新 first_visited_date
    second = await biz_client.post(
        "/api/v1/footprints/cities/light",
        headers=headers,
        json={
            "province": "四川省",
            "city": "成都市",
            "visited_date": "2025-05-01",
            "note": "二刷宽窄巷子",
        },
    )
    assert second.status_code == 201
    data2 = second.json()["data"]
    assert data2["is_newly_lit"] is False
    assert data2["footprint"]["visit_count"] == 2
    assert data2["footprint"]["first_visited_date"] == "2025-05-01"
    assert data2["footprint"]["last_visited_date"] == "2026-10-05"
    assert data2["footprint"]["note"] == "二刷宽窄巷子"


@pytest.mark.asyncio
async def test_light_city_wgs84_conversion_and_invalid_coords(biz_client: AsyncClient) -> None:
    headers = await _register_and_auth_headers(biz_client, "fp_user_02")

    # 传入 WGS-84 坐标自动纠偏为 GCJ-02
    wgs_resp = await biz_client.post(
        "/api/v1/footprints/cities/light",
        headers=headers,
        json={
            "province": "四川省",
            "city": "乐山市",
            "lng": 103.765568,
            "lat": 29.552106,
            "coord_type": "wgs84",
        },
    )
    assert wgs_resp.status_code == 201
    fp = wgs_resp.json()["data"]["footprint"]
    assert fp["center_lng"] != 103.765568
    assert fp["center_lat"] != 29.552106

    # 非国内范围经纬度 -> 400 / 50002
    bad_coord = await biz_client.post(
        "/api/v1/footprints/cities/light",
        headers=headers,
        json={
            "province": "海外",
            "city": "测试城",
            "lng": 2.3522,
            "lat": 48.8566,
        },
    )
    assert bad_coord.status_code == 400
    assert bad_coord.json()["code"] == int(ErrorCode.INVALID_COORDINATES)

    # 非内置城市且未传经纬度 -> 400 / 50002
    missing_coord = await biz_client.post(
        "/api/v1/footprints/cities/light",
        headers=headers,
        json={"province": "四川省", "city": "未知小城"},
    )
    assert missing_coord.status_code == 400
    assert missing_coord.json()["code"] == int(ErrorCode.INVALID_COORDINATES)


@pytest.mark.asyncio
async def test_footprints_global_bbox_and_cities_grouping(biz_client: AsyncClient) -> None:
    headers = await _register_and_auth_headers(biz_client, "fp_user_03")

    await biz_client.post(
        "/api/v1/footprints/cities/light",
        headers=headers,
        json={"province": "四川省", "city": "成都市"},
    )
    await biz_client.post(
        "/api/v1/footprints/cities/light",
        headers=headers,
        json={"province": "四川省", "city": "乐山市", "lng": 103.765568, "lat": 29.552106},
    )
    await biz_client.post(
        "/api/v1/footprints/cities/light",
        headers=headers,
        json={"province": "浙江省", "city": "杭州市"},
    )

    cities_resp = await biz_client.get("/api/v1/footprints/cities", headers=headers)
    assert cities_resp.status_code == 200
    cities_data = cities_resp.json()["data"]
    assert cities_data["province_count"] == 2
    assert cities_data["city_count"] == 3
    prov_map = {p["province"]: p["city_count"] for p in cities_data["provinces"]}
    assert prov_map == {"四川省": 2, "浙江省": 1}

    # bbox 仅圈选长三角区域，应只返回杭州市
    bbox_resp = await biz_client.get(
        "/api/v1/footprints/global",
        headers=headers,
        params={"bbox": "118.0,29.0,122.0,32.0"},
    )
    assert bbox_resp.status_code == 200
    markers = bbox_resp.json()["data"]["markers"]
    assert len(markers) == 1
    assert markers[0]["city"] == "杭州市"

    # 非法 bbox -> 400 / 50002
    bad_bbox = await biz_client.get(
        "/api/v1/footprints/global",
        headers=headers,
        params={"bbox": "122.0,32.0,118.0,29.0"},
    )
    assert bad_bbox.status_code == 400
    assert bad_bbox.json()["code"] == int(ErrorCode.INVALID_COORDINATES)


@pytest.mark.asyncio
async def test_footprint_update_delete_relight_and_user_isolation(biz_client: AsyncClient) -> None:
    headers_a = await _register_and_auth_headers(biz_client, "fp_owner_a")
    headers_b = await _register_and_auth_headers(biz_client, "fp_other_b")

    created = await biz_client.post(
        "/api/v1/footprints/cities/light",
        headers=headers_a,
        json={"province": "福建省", "city": "厦门市", "note": "鼓浪屿海风"},
    )
    fp_id = created.json()["data"]["footprint"]["footprint_id"]

    # 用户 B 越权修改或删除 -> 404 / 40006
    idor_patch = await biz_client.patch(
        f"/api/v1/footprints/cities/{fp_id}",
        headers=headers_b,
        json={"note": "越权篡改"},
    )
    assert idor_patch.status_code == 404
    assert idor_patch.json()["code"] == int(ErrorCode.FOOTPRINT_NOT_FOUND)

    idor_del = await biz_client.delete(f"/api/v1/footprints/cities/{fp_id}", headers=headers_b)
    assert idor_del.status_code == 404
    assert idor_del.json()["code"] == int(ErrorCode.FOOTPRINT_NOT_FOUND)

    # 本人编辑
    patched = await biz_client.patch(
        f"/api/v1/footprints/cities/{fp_id}",
        headers=headers_a,
        json={"note": "环岛路日落太美了", "visited_date": "2026-11-11"},
    )
    assert patched.status_code == 200
    assert patched.json()["data"]["note"] == "环岛路日落太美了"

    # 本人取消点亮后再重新点亮应正常恢复
    deleted = await biz_client.delete(f"/api/v1/footprints/cities/{fp_id}", headers=headers_a)
    assert deleted.status_code == 200
    assert deleted.json()["data"]["deleted_footprint_id"] == fp_id

    lit_after_del = await biz_client.get("/api/v1/footprints/cities", headers=headers_a)
    assert lit_after_del.json()["data"]["city_count"] == 0

    relit = await biz_client.post(
        "/api/v1/footprints/cities/light",
        headers=headers_a,
        json={"province": "福建省", "city": "厦门市"},
    )
    assert relit.status_code == 201
    assert relit.json()["data"]["is_newly_lit"] is True
    assert relit.json()["data"]["footprint"]["visit_count"] == 1


# ==================== 2. 城市旅行照片墙存档业务测试 ====================


@pytest.mark.asyncio
async def test_photo_wall_archive_auto_lights_city_and_links_footprints(
    biz_client: AsyncClient,
) -> None:
    headers = await _register_and_auth_headers(biz_client, "pw_user_01")

    archive_resp = await biz_client.post(
        "/api/v1/photo-wall/photos",
        headers=headers,
        json={
            "province": "四川省",
            "city": "成都市",
            "auto_light_city": True,
            "photos": [
                {
                    "object_key": "u/1/wall/cd_01.jpg",
                    "thumb_key": "u/1/wall/cd_01_thumb.jpg",
                    "title": "鹤鸣茶社盖碗茶",
                    "caption": "午后阳光洒在竹椅上",
                    "location_name": "人民公园鹤鸣茶社",
                    "taken_at": "2026-10-02T14:30:00+08:00",
                    "lng": 104.056321,
                    "lat": 30.656982,
                    "tags": ["慢游", "美食"],
                },
                {
                    "object_key": "u/1/wall/cd_02.jpg",
                    "thumb_key": "u/1/wall/cd_02_thumb.jpg",
                    "title": "宽窄巷子夜色",
                    "location_name": "宽窄巷子",
                    "taken_at": "2026-10-02T20:15:00+08:00",
                    "tags": ["夜景"],
                },
            ],
        },
    )
    assert archive_resp.status_code == 201
    data = archive_resp.json()["data"]
    assert data["city_auto_lit"] is True
    assert data["footprint_id"] is not None
    assert data["archived_count"] == 2
    assert data["items"][0]["is_city_cover"] is True
    assert data["items"][1]["is_city_cover"] is False
    assert data["items"][0]["taken_at"] == "2026-10-02T14:30:00+08:00"

    # 校验足迹地图自动同步照片数量与预览图
    fp_global = await biz_client.get("/api/v1/footprints/global", headers=headers)
    assert fp_global.status_code == 200
    markers = fp_global.json()["data"]["markers"]
    assert len(markers) == 1
    assert markers[0]["city"] == "成都市"
    assert markers[0]["photo_count"] == 2
    assert len(markers[0]["preview_photos"]) == 2

    # 校验照片墙城市分组封面总览
    groups_resp = await biz_client.get("/api/v1/photo-wall/cities", headers=headers)
    assert groups_resp.status_code == 200
    groups_data = groups_resp.json()["data"]
    assert groups_data["total_cities"] == 1
    assert groups_data["total_photos"] == 2
    assert groups_data["cities"][0]["city"] == "成都市"
    assert "美食" in groups_data["cities"][0]["tags"]


@pytest.mark.asyncio
async def test_photo_wall_query_update_set_cover_and_delete_fallback(
    biz_client: AsyncClient,
) -> None:
    headers = await _register_and_auth_headers(biz_client, "pw_user_02")

    archived = (
        await biz_client.post(
            "/api/v1/photo-wall/photos",
            headers=headers,
            json={
                "province": "云南省",
                "city": "大理白族自治州",
                "photos": [
                    {
                        "object_key": "u/1/wall/dl_1.jpg",
                        "thumb_key": "u/1/wall/dl_1_thumb.jpg",
                        "title": "洱海日出",
                        "tags": ["日出", "风景"],
                    },
                    {
                        "object_key": "u/1/wall/dl_2.jpg",
                        "thumb_key": "u/1/wall/dl_2_thumb.jpg",
                        "title": "喜洲麦田",
                        "tags": ["田园"],
                    },
                ],
            },
        )
    ).json()["data"]
    p1_id = archived["items"][0]["id"]
    p2_id = archived["items"][1]["id"]

    # 按标签筛选照片墙
    by_tag = await biz_client.get(
        "/api/v1/photo-wall/photos",
        headers=headers,
        params={"city": "大理", "tag": "田园"},
    )
    assert by_tag.status_code == 200
    assert by_tag.json()["data"]["total"] == 1
    assert by_tag.json()["data"]["items"][0]["id"] == p2_id

    # 编辑照片故事
    updated = await biz_client.patch(
        f"/api/v1/photo-wall/photos/{p2_id}",
        headers=headers,
        json={"caption": "风吹麦浪配现烤破酥粑粑", "tags": ["田园", "美食"]},
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["caption"] == "风吹麦浪配现烤破酥粑粑"
    assert updated.json()["data"]["tags"] == ["田园", "美食"]

    # 切换城市封面到 p2
    cover_resp = await biz_client.post(
        f"/api/v1/photo-wall/photos/{p2_id}/set-cover",
        headers=headers,
    )
    assert cover_resp.status_code == 200
    assert cover_resp.json()["data"]["cover_photo_id"] == p2_id

    # 删除当前封面 p2，p1 应自动递补成为新封面
    del_resp = await biz_client.delete(f"/api/v1/photo-wall/photos/{p2_id}", headers=headers)
    assert del_resp.status_code == 200

    p1_detail = await biz_client.get(f"/api/v1/photo-wall/photos/{p1_id}", headers=headers)
    assert p1_detail.status_code == 200
    assert p1_detail.json()["data"]["is_city_cover"] is True


@pytest.mark.asyncio
async def test_photo_wall_validation_and_user_isolation(biz_client: AsyncClient) -> None:
    headers_a = await _register_and_auth_headers(biz_client, "pw_owner_a")
    headers_b = await _register_and_auth_headers(biz_client, "pw_other_b")

    # 不支持的 MIME -> 400 / 40005
    bad_mime = await biz_client.post(
        "/api/v1/photo-wall/photos",
        headers=headers_a,
        json={
            "province": "北京市",
            "city": "北京市",
            "photos": [
                {
                    "object_key": "u/1/bad.mp4",
                    "thumb_key": "u/1/bad_t.jpg",
                    "mime_type": "video/mp4",
                }
            ],
        },
    )
    assert bad_mime.status_code == 400
    assert bad_mime.json()["code"] == int(ErrorCode.UNSUPPORTED_MEDIA_TYPE)

    # 超过单次 50 张上限 -> 400 / 40004
    too_many = await biz_client.post(
        "/api/v1/photo-wall/photos",
        headers=headers_a,
        json={
            "province": "北京市",
            "city": "北京市",
            "photos": [
                {"object_key": f"u/1/p{i}.jpg", "thumb_key": f"u/1/t{i}.jpg"}
                for i in range(51)
            ],
        },
    )
    assert too_many.status_code == 400
    assert too_many.json()["code"] == int(ErrorCode.PHOTO_LIMIT_EXCEEDED)

    # 创建后验证跨用户隔离
    ok = await biz_client.post(
        "/api/v1/photo-wall/photos",
        headers=headers_a,
        json={
            "province": "北京市",
            "city": "北京市",
            "photos": [{"object_key": "u/1/bj.jpg", "thumb_key": "u/1/bj_t.jpg"}],
        },
    )
    photo_id = ok.json()["data"]["items"][0]["id"]

    idor = await biz_client.get(f"/api/v1/photo-wall/photos/{photo_id}", headers=headers_b)
    assert idor.status_code == 404
    assert idor.json()["code"] == int(ErrorCode.PHOTO_WALL_ITEM_NOT_FOUND)


# ==================== 3. 旅游攻略管理与语音写攻略业务测试 ====================


@pytest.mark.asyncio
async def test_manual_guide_crud_filtering_and_isolation(biz_client: AsyncClient) -> None:
    headers_a = await _register_and_auth_headers(biz_client, "guide_owner_a")
    headers_b = await _register_and_auth_headers(biz_client, "guide_other_b")

    created = await biz_client.post(
        "/api/v1/guides",
        headers=headers_a,
        json={
            "title": "西安三日盛唐碳水漫游攻略",
            "city": "西安",
            "content": "Day 1 兵马俑 + 华清宫；Day 2 陕历博 + 城墙日落 + 大唐不夜城。",
            "days": 3,
            "budget": 1800,
            "companion_type": "friends",
            "tags": ["人文", "美食"],
            "highlights": ["兵马俑建议请官方讲解", "陕历博提前抢票"],
            "status": "draft",
        },
    )
    assert created.status_code == 201
    guide = created.json()["data"]
    guide_id = guide["id"]
    assert guide["city"] == "西安市"
    assert guide["province"] == "陕西省"
    assert guide["source_type"] == "manual"
    assert guide["status"] == "draft"

    # 筛选与搜索
    listed = await biz_client.get(
        "/api/v1/guides",
        headers=headers_a,
        params={"city": "西安", "status": "draft", "q": "碳水"},
    )
    assert listed.status_code == 200
    assert listed.json()["data"]["total"] == 1

    # 编辑并发布
    updated = await biz_client.patch(
        f"/api/v1/guides/{guide_id}",
        headers=headers_a,
        json={"status": "published", "budget": 2000},
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["status"] == "published"
    assert updated.json()["data"]["budget"] == 2000

    # 越权访问拦截 -> 404 / 60001
    idor = await biz_client.get(f"/api/v1/guides/{guide_id}", headers=headers_b)
    assert idor.status_code == 404
    assert idor.json()["code"] == int(ErrorCode.GUIDE_NOT_FOUND)

    # 软删除
    deleted = await biz_client.delete(f"/api/v1/guides/{guide_id}", headers=headers_a)
    assert deleted.status_code == 200
    assert deleted.json()["data"]["deleted_guide_id"] == guide_id

    after_del = await biz_client.get(f"/api/v1/guides/{guide_id}", headers=headers_a)
    assert after_del.status_code == 404
    assert after_del.json()["code"] == int(ErrorCode.GUIDE_NOT_FOUND)


@pytest.mark.asyncio
async def test_voice_to_guide_extraction_preview_save_and_append(biz_client: AsyncClient) -> None:
    headers = await _register_and_auth_headers(biz_client, "voice_user_01")

    spoken = (
        "这周末和朋友去成都玩了三天，人均花了1500块。"
        "第一天逛了宽窄巷子和人民公园喝盖碗茶，晚上吃老灶火锅太香了。"
        "第二天早起看大熊猫基地，避坑提示：大熊猫基地一定要早上八点前入园！"
    )

    # 1) 仅预览模式不落库
    preview_resp = await biz_client.post(
        "/api/v1/guides/voice",
        headers=headers,
        json={"transcript": spoken, "save_as_draft": False},
    )
    assert preview_resp.status_code == 201
    preview = preview_resp.json()["data"]
    assert preview["saved"] is False
    assert preview["guide_id"] is None
    parsed = preview["parsed"]
    assert parsed["city"] == "成都市"
    assert parsed["province"] == "四川省"
    assert parsed["days"] == 3
    assert parsed["budget"] == 1500
    assert parsed["companion_type"] == "friends"
    assert "美食" in parsed["tags"]
    assert "避坑" in parsed["tags"]
    assert "## 实用贴士与避坑提醒" in parsed["content"]

    # 确认仅预览未入库
    list_before = await biz_client.get("/api/v1/guides", headers=headers)
    assert list_before.json()["data"]["total"] == 0

    # 2) 落库保存语音攻略
    saved_resp = await biz_client.post(
        "/api/v1/guides/voice",
        headers=headers,
        json={
            "transcript": spoken,
            "audio_key": "u/1/voice/cd_trip.m4a",
            "duration_sec": 45,
            "save_as_draft": True,
        },
    )
    assert saved_resp.status_code == 201
    saved_data = saved_resp.json()["data"]
    assert saved_data["saved"] is True
    guide_id = saved_data["guide_id"]
    assert guide_id is not None
    assert saved_data["parsed"]["source_type"] == "voice"
    assert saved_data["parsed"]["voice_duration_sec"] == 45
    assert saved_data["parsed"]["voice_audio_url"].endswith("/u/1/voice/cd_trip.m4a")

    # 3) 追加第二段语音补充内容
    append_resp = await biz_client.post(
        f"/api/v1/guides/{guide_id}/append-voice",
        headers=headers,
        json={
            "transcript": "第三天去太古里方所书店拍照，傍晚顺便逛夜市打卡蛋烘糕。",
            "duration_sec": 20,
            "section_title": "Day 3 语音补充",
        },
    )
    assert append_resp.status_code == 200
    appended = append_resp.json()["data"]
    assert appended["voice_duration_sec"] == 65
    assert "## Day 3 语音补充" in appended["content"]
    assert "拍照" in appended["tags"]

    # 4) 未传有效语音转写文本 -> 400 / 60002
    empty_voice = await biz_client.post(
        "/api/v1/guides/voice",
        headers=headers,
        json={"transcript": "   ", "audio_key": "u/1/voice/empty.m4a"},
    )
    assert empty_voice.status_code == 400
    assert empty_voice.json()["code"] == int(ErrorCode.VOICE_TRANSCRIPTION_FAILED)


# ==================== 4. 城市探索与天气智能推荐业务测试 ====================


@pytest.mark.asyncio
async def test_explore_cities_and_detail_integrate_user_data(biz_client: AsyncClient) -> None:
    headers = await _register_and_auth_headers(biz_client, "explore_user_01")

    # 先通过照片墙自动点亮成都并创建一篇成都攻略
    await biz_client.post(
        "/api/v1/photo-wall/photos",
        headers=headers,
        json={
            "province": "四川省",
            "city": "成都市",
            "photos": [{"object_key": "u/1/cd.jpg", "thumb_key": "u/1/cd_t.jpg"}],
        },
    )
    await biz_client.post(
        "/api/v1/guides",
        headers=headers,
        json={"title": "成都周末记", "city": "成都市", "content": "逛吃成都"},
    )

    list_resp = await biz_client.get(
        "/api/v1/explore/cities",
        headers=headers,
        params={"tag": "food"},
    )
    assert list_resp.status_code == 200
    items = list_resp.json()["data"]["items"]
    chengdu_card = next(item for item in items if item["city"] == "成都市")
    assert chengdu_card["is_lit"] is True
    assert chengdu_card["photo_count"] == 1

    # only_unvisited=true 应排除已点亮的成都市
    unvisited = await biz_client.get(
        "/api/v1/explore/cities",
        headers=headers,
        params={"only_unvisited": True},
    )
    unvisited_cities = {item["city"] for item in unvisited.json()["data"]["items"]}
    assert "成都市" not in unvisited_cities

    # 城市探索详情融合实时天气、景点推荐与个人攻略数
    detail = await biz_client.get("/api/v1/explore/cities/成都", headers=headers)
    assert detail.status_code == 200
    detail_data = detail.json()["data"]
    assert detail_data["city_info"]["city"] == "成都市"
    assert detail_data["guide_count"] == 1
    assert detail_data["weather"]["city"] == "成都市"
    assert len(detail_data["spots"]) >= 3
    assert len(detail_data["travel_tips"]) >= 2

    # 未知城市 -> 404 / 70001
    not_found = await biz_client.get("/api/v1/explore/cities/亚特兰蒂斯", headers=headers)
    assert not_found.status_code == 404
    assert not_found.json()["code"] == int(ErrorCode.EXPLORE_CITY_NOT_FOUND)


@pytest.mark.asyncio
async def test_explore_weather_cache_and_amap_source(biz_client: AsyncClient) -> None:
    headers = await _register_and_auth_headers(biz_client, "explore_user_02")

    # 首次查询杭州（外部天气源不可用时降级内置兜底小雨）-> fallback，第二次命中 Redis 缓存 -> cache
    with patch(
        "app.services.explore_service.ExploreService._fetch_open_meteo_batch",
        new=AsyncMock(return_value={}),
    ):
        first = await biz_client.get(
            "/api/v1/explore/weather",
            headers=headers,
            params={"city": "杭州"},
        )
    assert first.status_code == 200
    w1 = first.json()["data"]
    assert w1["city"] == "杭州市"
    assert w1["weather_category"] == "rainy"
    assert w1["umbrella_needed"] is True
    assert w1["outdoor_suitable"] is False
    assert w1["data_source"] == "fallback"
    assert len(w1["forecast"]) == 3

    second = await biz_client.get(
        "/api/v1/explore/weather",
        headers=headers,
        params={"city": "杭州市"},
    )
    assert second.status_code == 200
    assert second.json()["data"]["data_source"] == "cache"

    # 模拟 Open-Meteo 实时天气返回 + force_refresh 跳过缓存
    fake_om = {
        "330100": {
            "weather": "晴",
            "temp_c": 11,
            "humidity": 52,
            "wind_dir": "西北",
            "wind_power": "≤3",
            "report_time": "2026-12-10 17:15",
            "forecast": [],
        }
    }
    with patch(
        "app.services.explore_service.ExploreService._fetch_open_meteo_batch",
        new=AsyncMock(return_value=fake_om),
    ):
        om_resp = await biz_client.get(
            "/api/v1/explore/weather",
            headers=headers,
            params={"city": "杭州", "force_refresh": True},
        )
    assert om_resp.status_code == 200
    om_w = om_resp.json()["data"]
    assert om_w["data_source"] == "open-meteo"
    assert om_w["temperature_c"] == 11
    assert om_w["weather"] == "晴"
    assert om_w["report_time"] == "2026-12-10 17:15"

    # 模拟高德天气 API 实时返回
    fake_amap = {
        "live": {
            "weather": "晴",
            "temperature": "24",
            "humidity": "48",
            "winddirection": "东南",
            "windpower": "≤3",
            "reporttime": "2026-12-09 14:00:00",
        },
        "casts": [
            {"date": "2026-12-09", "dayweather": "晴", "nightweather": "晴", "nighttemp": "16", "daytemp": "25"},
            {"date": "2026-12-10", "dayweather": "多云", "nightweather": "多云", "nighttemp": "15", "daytemp": "23"},
        ],
    }
    with patch(
        "app.services.explore_service.ExploreService._fetch_amap_weather",
        new=AsyncMock(return_value=fake_amap),
    ):
        amap_resp = await biz_client.get(
            "/api/v1/explore/weather",
            headers=headers,
            params={"city": "厦门"},
        )
    assert amap_resp.status_code == 200
    amap_w = amap_resp.json()["data"]
    assert amap_w["data_source"] == "amap"
    assert amap_w["temperature_c"] == 24
    assert amap_w["outdoor_suitable"] is True
    assert amap_w["travel_suitability_score"] >= 90


@pytest.mark.asyncio
async def test_weather_smart_recommendations_city_and_national(biz_client: AsyncClient) -> None:
    headers = await _register_and_auth_headers(biz_client, "explore_user_03")

    with patch(
        "app.services.explore_service.ExploreService._fetch_open_meteo_batch",
        new=AsyncMock(return_value={}),
    ):
        # 1) 雨天城市（杭州默认小雨）-> 室内景点优先推荐，并提示雨具清单
        rainy_rec = await biz_client.get(
            "/api/v1/explore/recommendations",
            headers=headers,
            params={"city": "杭州"},
        )
        assert rainy_rec.status_code == 200
        rainy_data = rainy_rec.json()["data"]
        assert rainy_data["mode"] == "city"
        assert rainy_data["weather"]["umbrella_needed"] is True
        assert rainy_data["recommended_spots"][0]["indoor"] is True
        assert any("雨伞" in item for item in rainy_data["packing_checklist"])

        # 2) 晴好舒适城市（大理默认晴 19°C）+ 风景偏好 -> 户外风景景点排第一
        sunny_rec = await biz_client.get(
            "/api/v1/explore/recommendations",
            headers=headers,
            params={"city": "大理", "preference": "scenery"},
        )
        assert sunny_rec.status_code == 200
        sunny_data = sunny_rec.json()["data"]
        assert sunny_data["mode"] == "city"
        assert sunny_data["weather"]["outdoor_suitable"] is True
        assert sunny_data["recommended_spots"][0]["indoor"] is False

        # 3) 全国智能城市榜 + 排除已点亮城市
        await biz_client.post(
            "/api/v1/footprints/cities/light",
            headers=headers,
            json={"province": "云南省", "city": "大理白族自治州"},
        )
        nat_rec = await biz_client.get(
            "/api/v1/explore/recommendations",
            headers=headers,
            params={"preference": "food", "exclude_visited": True, "limit": 5},
        )
        assert nat_rec.status_code == 200
        nat_data = nat_rec.json()["data"]
        assert nat_data["mode"] == "national"
        assert len(nat_data["recommended_cities"]) == 5
        scores = [c["match_score"] for c in nat_data["recommended_cities"]]
        assert scores == sorted(scores, reverse=True)
        assert all(c["city"] != "大理白族自治州" for c in nat_data["recommended_cities"])
        assert all(len(c["recommend_reasons"]) >= 1 for c in nat_data["recommended_cities"])


# ==================== 5. 迁移脚本 0002 验证 ====================


def test_business_modules_migration_0002_upgrade_and_downgrade() -> None:
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "20261209_0002_create_business_modules_tables.py"
    )
    spec = importlib.util.spec_from_file_location("migration_0002", migration_path)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    sync_engine = create_engine("sqlite:///:memory:")
    with sync_engine.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            migration.upgrade()

        tables = set(inspect(conn).get_table_names())
        assert {"city_footprints", "city_photo_walls", "travel_guides"}.issubset(tables)

        with Operations.context(ctx):
            migration.downgrade()

        tables_after = set(inspect(conn).get_table_names())
        assert not ({"city_footprints", "city_photo_walls", "travel_guides"} & tables_after)
    sync_engine.dispose()
