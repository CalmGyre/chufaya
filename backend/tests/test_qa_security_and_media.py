"""联调体检与安全加固回归测试（API 对齐、媒体预签名直传、越权防护、防爆破与防泄露）。"""

from collections.abc import AsyncGenerator
from unittest.mock import patch

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.deps import get_redis_client
from app.core.config import Settings
from app.core.database import get_db
from app.core.exceptions import ErrorCode
from app.main import create_app
from app.models.city_footprint import CityFootprint
from app.models.city_photo_wall import CityPhotoWall
from app.models.travel_guide import TravelGuide
from app.models.user import User
from tests.test_auth import FakeAsyncRedis


@pytest_asyncio.fixture
async def qa_db_factory() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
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
def qa_redis() -> FakeAsyncRedis:
    return FakeAsyncRedis()


@pytest.fixture
def qa_app(
    qa_db_factory: async_sessionmaker[AsyncSession],
    qa_redis: FakeAsyncRedis,
) -> FastAPI:
    app = create_app()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with qa_db_factory() as session:
            yield session

    def override_get_redis() -> FakeAsyncRedis:
        return qa_redis

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_redis_client] = override_get_redis
    return app


@pytest_asyncio.fixture
async def qa_client(qa_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    async with AsyncClient(
        transport=ASGITransport(app=qa_app),
        base_url="http://test",
    ) as client:
        yield client


async def _register(client: AsyncClient, account: str) -> tuple[int, dict[str, str]]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"account": account, "password": "StrongPassword123"},
    )
    assert resp.status_code == 201
    data = resp.json()["data"]
    return int(data["user"]["id"]), {"Authorization": f"Bearer {data['access_token']}"}


@pytest.mark.asyncio
async def test_api_contract_fixes_indoor_tag_lhasa_and_photo_wall_story_search(
    qa_client: AsyncClient,
) -> None:
    uid, headers = await _register(qa_client, "qa_contract_01")

    # API-1: explore/cities?tag=indoor 返回含室内景点的城市，不再恒为空
    indoor_resp = await qa_client.get(
        "/api/v1/explore/cities",
        headers=headers,
        params={"tag": "indoor"},
    )
    assert indoor_resp.status_code == 200
    assert indoor_resp.json()["data"]["total"] >= 10

    # API-2: 拉萨市与兰州市均已内置，探索详情均不 404
    for city in ("拉萨市", "兰州市"):
        detail_resp = await qa_client.get(f"/api/v1/explore/cities/{city}", headers=headers)
        assert detail_resp.status_code == 200
        assert detail_resp.json()["data"]["city_info"]["city"] == city

    # API-5: /photo-wall/cities?q= 同样支持按照片标题与故事 caption 搜索
    arch = await qa_client.post(
        "/api/v1/photo-wall/photos",
        headers=headers,
        json={
            "province": "四川省",
            "city": "成都市",
            "photos": [
                {
                    "object_key": f"u/{uid}/photo-wall/tea.jpg",
                    "thumb_key": f"u/{uid}/photo-wall/tea_thumb.jpg",
                    "title": "竹椅盖碗茶",
                    "caption": "独家记忆关键词XYZZY",
                }
            ],
        },
    )
    assert arch.status_code == 201

    cities_q = await qa_client.get(
        "/api/v1/photo-wall/cities",
        headers=headers,
        params={"q": "XYZZY"},
    )
    assert cities_q.status_code == 200
    assert cities_q.json()["data"]["total_cities"] == 1
    assert cities_q.json()["data"]["total_photos"] == 1


@pytest.mark.asyncio
async def test_media_presign_validation_and_scoped_keys(qa_client: AsyncClient) -> None:
    uid, headers = await _register(qa_client, "qa_media_01")

    with patch(
        "app.api.v1.media.storage_client.generate_presigned_put_url",
        side_effect=lambda object_key, **_kwargs: f"https://s3.local/put/{object_key}",
    ):
        ok_resp = await qa_client.post(
            "/api/v1/media/presign",
            headers=headers,
            json={
                "scene": "photo_wall",
                "files": [
                    {
                        "client_asset_id": "local_001",
                        "mime_type": "image/png",
                        "file_size": 1024 * 500,
                        "need_thumb": True,
                    }
                ],
            },
        )
    assert ok_resp.status_code == 200
    item = ok_resp.json()["data"]["items"][0]
    assert item["object_key"].startswith(f"u/{uid}/photo-wall/")
    assert item["object_key"].endswith(".png")
    assert item["thumb_key"].startswith(f"u/{uid}/photo-wall/")
    assert item["thumb_key"].endswith("_thumb.png")
    assert item["upload_url"].startswith("https://s3.local/put/")
    assert item["thumb_upload_url"].startswith("https://s3.local/put/")

    # 不支持的 MIME（如 SVG / GIF）-> 400 / 40005
    bad_mime = await qa_client.post(
        "/api/v1/media/presign",
        headers=headers,
        json={
            "scene": "photo_wall",
            "files": [{"client_asset_id": "bad_1", "mime_type": "image/svg+xml"}],
        },
    )
    assert bad_mime.status_code == 400
    assert bad_mime.json()["code"] == int(ErrorCode.UNSUPPORTED_MEDIA_TYPE)

    # 超过 10MB 图片上限 -> 400 / 10001
    oversized = await qa_client.post(
        "/api/v1/media/presign",
        headers=headers,
        json={
            "scene": "photo_wall",
            "files": [
                {
                    "client_asset_id": "big_1",
                    "mime_type": "image/jpeg",
                    "file_size": 12 * 1024 * 1024,
                }
            ],
        },
    )
    assert oversized.status_code == 400
    assert oversized.json()["code"] == int(ErrorCode.VALIDATION_ERROR)


@pytest.mark.asyncio
async def test_storage_key_idor_and_path_traversal_blocked(qa_client: AsyncClient) -> None:
    uid_a, _headers_a = await _register(qa_client, "qa_idor_a")
    _uid_b, headers_b = await _register(qa_client, "qa_idor_b")

    # 用户 B 企图引用用户 A 的对象存储 Key -> 403 / 10003
    idor_wall = await qa_client.post(
        "/api/v1/photo-wall/photos",
        headers=headers_b,
        json={
            "province": "北京市",
            "city": "北京市",
            "photos": [
                {
                    "object_key": f"u/{uid_a}/photo-wall/private.jpg",
                    "thumb_key": f"u/{uid_a}/photo-wall/private_thumb.jpg",
                }
            ],
        },
    )
    assert idor_wall.status_code == 403
    assert idor_wall.json()["code"] == int(ErrorCode.FORBIDDEN)

    idor_fp = await qa_client.post(
        "/api/v1/footprints/cities/light",
        headers=headers_b,
        json={
            "province": "北京市",
            "city": "北京市",
            "cover_key": f"u/{uid_a}/photo-wall/private_thumb.jpg",
        },
    )
    assert idor_fp.status_code == 403
    assert idor_fp.json()["code"] == int(ErrorCode.FORBIDDEN)

    idor_guide = await qa_client.post(
        "/api/v1/guides",
        headers=headers_b,
        json={
            "title": "测试攻略",
            "city": "北京市",
            "content": "内容",
            "cover_key": f"u/{uid_a}/guide-cover/c.jpg",
        },
    )
    assert idor_guide.status_code == 403
    assert idor_guide.json()["code"] == int(ErrorCode.FORBIDDEN)

    # 路径穿越与查询串注入 -> 422 / 10001
    for bad_key in ("u/2/../../secret.jpg", "u/2/photo.jpg?x=1", "u/2/photo%2e%2e.jpg"):
        resp = await qa_client.post(
            "/api/v1/footprints/cities/light",
            headers=headers_b,
            json={"province": "北京市", "city": "北京市", "cover_key": bad_key},
        )
        assert resp.status_code == 422
        assert resp.json()["code"] == int(ErrorCode.VALIDATION_ERROR)


@pytest.mark.asyncio
async def test_security_hardening_no_password_echo_openapi_hidden_like_escape_and_budget_overflow(
    qa_client: AsyncClient,
) -> None:
    # SEC-5: 422 校验错误严禁回显提交的明文密码（即使开启 APP_DEBUG）
    with patch("app.main.settings.APP_DEBUG", True):
        bad_reg = await qa_client.post(
            "/api/v1/auth/register",
            json={"account": "qa_echo01", "password": "Pwd123!"},
        )
    assert bad_reg.status_code == 422
    assert "Pwd123!" not in bad_reg.text
    assert "input" not in bad_reg.json()["data"]["errors"][0]

    # SEC-5: 默认 APP_DEBUG=False 下 /openapi.json 关闭
    openapi_resp = await qa_client.get("/openapi.json")
    assert openapi_resp.status_code == 404

    # SEC-11: 非法 X-Request-ID 被重置为安全 req_* 格式
    req_id_resp = await qa_client.get(
        "/healthz",
        headers={"X-Request-ID": "bad header value\twith spaces"},
    )
    assert req_id_resp.headers["X-Request-ID"].startswith("req_")

    # SEC-7: 登录防爆破对账号大小写一视同仁，禁止通过变换大小写绕过 5 次锁定
    await _register(qa_client, "CaseLockUser")
    variants = ["CaseLockUser", "caselockuser", "CASELOCKUSER", "cAsElOcKuSeR", "Caselockuser"]
    for idx, acc in enumerate(variants):
        r = await qa_client.post(
            "/api/v1/auth/login",
            json={"account": acc, "password": "WrongPassword999"},
        )
        if idx < 4:
            assert r.status_code == 400
        else:
            assert r.status_code == 429
            assert r.json()["code"] == int(ErrorCode.LOGIN_LOCKED)

    # SEC-9: LIKE 通配符 % 不应误匹配无关攻略
    _uid, headers = await _register(qa_client, "qa_like_01")
    await qa_client.post(
        "/api/v1/guides",
        headers=headers,
        json={"title": "杭州西湖漫步", "city": "杭州市", "content": "普通文本内容"},
    )
    wild = await qa_client.get("/api/v1/guides", headers=headers, params={"q": "%"})
    assert wild.status_code == 200
    assert wild.json()["data"]["total"] == 0

    # SEC-10: 超大数字语音预算不会引发 OverflowError 500
    huge_voice = await qa_client.post(
        "/api/v1/guides/voice",
        headers=headers,
        json={
            "transcript": f"去成都玩了两天，预算{'9' * 400}千，打卡熊猫基地。",
            "save_as_draft": False,
        },
    )
    assert huge_voice.status_code == 201
    parsed_budget = huge_voice.json()["data"]["parsed"]["budget"]
    assert parsed_budget is None or 0 <= parsed_budget <= 1_000_000


def test_production_settings_reject_default_secrets_and_wildcard_cors() -> None:
    with pytest.raises(ValidationError):
        Settings(APP_ENV="production", APP_DEBUG=False)

    with pytest.raises(ValidationError):
        Settings(APP_ENV="development", CORS_ORIGINS=["*"])
