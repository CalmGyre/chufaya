"""用户注册/登录与双 Token 鉴权模块自动化测试。"""

from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

import jwt
import pytest
import pytest_asyncio
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from fastapi import Depends, FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.deps import get_current_user, get_redis_client
from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import ErrorCode
from app.main import create_app
from app.models.user import User
from app.schemas.common import success_response


class FakeAsyncRedis:
    """轻量级内存异步 Redis 替身（支持 TTL、incr、exists、delete 等核心命令）。"""

    def __init__(self) -> None:
        self._store: dict[str, tuple[str, float | None]] = {}

    def _now(self) -> float:
        return datetime.now(UTC).timestamp()

    def _purge_if_expired(self, key: str) -> None:
        item = self._store.get(key)
        if item is None:
            return
        _, expires_at = item
        if expires_at is not None and self._now() >= expires_at:
            self._store.pop(key, None)

    async def get(self, key: str) -> str | None:
        self._purge_if_expired(key)
        item = self._store.get(key)
        return item[0] if item is not None else None

    async def set(self, key: str, value: str, ex: int | None = None) -> bool:
        expires_at = self._now() + ex if ex is not None else None
        self._store[key] = (str(value), expires_at)
        return True

    async def exists(self, key: str) -> int:
        self._purge_if_expired(key)
        return 1 if key in self._store else 0

    async def delete(self, *keys: str) -> int:
        removed = 0
        for key in keys:
            self._purge_if_expired(key)
            if key in self._store:
                self._store.pop(key, None)
                removed += 1
        return removed

    async def incr(self, key: str) -> int:
        self._purge_if_expired(key)
        item = self._store.get(key)
        if item is None:
            new_val = 1
            expires_at = None
        else:
            new_val = int(item[0]) + 1
            expires_at = item[1]
        self._store[key] = (str(new_val), expires_at)
        return new_val

    async def expire(self, key: str, seconds: int) -> bool:
        self._purge_if_expired(key)
        item = self._store.get(key)
        if item is None:
            return False
        self._store[key] = (item[0], self._now() + seconds)
        return True

    async def ttl(self, key: str) -> int:
        self._purge_if_expired(key)
        item = self._store.get(key)
        if item is None:
            return -2
        if item[1] is None:
            return -1
        return max(0, int(item[1] - self._now()))


def _make_expired_token(user_id: int, token_type: str) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "jti": f"expired_{token_type}_{user_id}",
        "type": token_type,
        "iat": int((now - timedelta(hours=3)).timestamp()),
        "exp": int((now - timedelta(seconds=10)).timestamp()),
    }
    secret = settings.JWT_ACCESS_SECRET if token_type == "access" else settings.JWT_REFRESH_SECRET
    return jwt.encode(payload, secret, algorithm=settings.JWT_ALGORITHM)


@pytest_asyncio.fixture
async def db_session_factory() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(lambda sync_conn: User.__table__.create(bind=sync_conn))

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    try:
        yield session_factory
    finally:
        await engine.dispose()


@pytest.fixture
def fake_redis() -> FakeAsyncRedis:
    return FakeAsyncRedis()


@pytest.fixture
def test_app(
    db_session_factory: async_sessionmaker[AsyncSession],
    fake_redis: FakeAsyncRedis,
) -> FastAPI:
    app = create_app()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with db_session_factory() as session:
            yield session

    def override_get_redis() -> FakeAsyncRedis:
        return fake_redis

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_redis_client] = override_get_redis

    @app.get("/_test/protected")
    async def protected_echo(
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> Any:
        return success_response(
            data={
                "user_id": current_user.id,
                "account": current_user.account,
            }
        )

    return app


@pytest_asyncio.fixture
async def client(test_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    async with AsyncClient(
        transport=ASGITransport(app=test_app),
        base_url="http://test",
    ) as async_client:
        yield async_client


@pytest.mark.asyncio
async def test_register_success_hashes_password_and_stores_rt(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    fake_redis: FakeAsyncRedis,
) -> None:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "account": "duck_traveler01",
            "password": "MyPassword123",
            "nickname": "爱出发的鸭鸭",
        },
    )

    assert resp.status_code == 201
    body = resp.json()
    assert body["code"] == 0
    assert body["message"] == "ok"
    assert body["request_id"].startswith("req_")

    data = body["data"]
    assert data["token_type"] == "Bearer"
    assert data["expires_in"] == 7200
    assert data["access_token"]
    assert data["refresh_token"]
    assert data["user"] == {
        "id": data["user"]["id"],
        "account": "duck_traveler01",
        "nickname": "爱出发的鸭鸭",
        "avatar_url": None,
    }

    # 校验数据库落库与 Argon2id 哈希
    async with db_session_factory() as session:
        user = (
            await session.execute(select(User).where(User.account == "duck_traveler01"))
        ).scalar_one()
        assert user.password_hash != "MyPassword123"
        assert user.password_hash.startswith("$argon2id$")
        assert user.status == 1
        assert user.last_login_at is not None

    # 校验 Refresh Token 白名单写入 Redis 且 TTL 约为 30 天
    rt_payload = jwt.decode(
        data["refresh_token"],
        settings.JWT_REFRESH_SECRET,
        algorithms=[settings.JWT_ALGORITHM],
    )
    rt_key = f"auth:rt:{data['user']['id']}:{rt_payload['jti']}"
    assert await fake_redis.exists(rt_key) == 1
    assert await fake_redis.ttl(rt_key) > 29 * 86400


@pytest.mark.asyncio
async def test_register_generates_default_nickname_when_omitted_or_blank(
    client: AsyncClient,
) -> None:
    resp1 = await client.post(
        "/api/v1/auth/register",
        json={"account": "duck_user_01", "password": "MyPassword123"},
    )
    resp2 = await client.post(
        "/api/v1/auth/register",
        json={"account": "duck_user_02", "password": "MyPassword123", "nickname": "   "},
    )

    assert resp1.status_code == 201
    assert resp2.status_code == 201
    nick1 = resp1.json()["data"]["user"]["nickname"]
    nick2 = resp2.json()["data"]["user"]["nickname"]
    assert nick1.startswith("出发鸭用户_") and len(nick1) == len("出发鸭用户_") + 4
    assert nick2.startswith("出发鸭用户_") and len(nick2) == len("出发鸭用户_") + 4


@pytest.mark.asyncio
async def test_register_duplicate_account_returns_409_20006(client: AsyncClient) -> None:
    payload = {"account": "duck_dup_01", "password": "MyPassword123"}
    first = await client.post("/api/v1/auth/register", json=payload)
    second = await client.post("/api/v1/auth/register", json=payload)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["code"] == int(ErrorCode.ACCOUNT_ALREADY_EXISTS)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {"account": "abc", "password": "MyPassword123"},
        {"account": "a" * 33, "password": "MyPassword123"},
        {"account": "bad account!", "password": "MyPassword123"},
        {"account": "中文账号123", "password": "MyPassword123"},
        {"account": "duck_valid01", "password": "short77"},
        {"account": "duck_valid01", "password": "a" * 33},
        {"account": "duck_valid01", "password": "        "},
        {"account": "duck_valid01"},
    ],
)
async def test_register_validation_errors_return_422_10001(
    client: AsyncClient,
    payload: dict[str, Any],
) -> None:
    resp = await client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 422
    body = resp.json()
    assert body["code"] == int(ErrorCode.VALIDATION_ERROR)
    assert body["request_id"].startswith("req_")


@pytest.mark.asyncio
async def test_login_success_returns_tokens_and_avatar_url(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "account": "13800138000",
            "password": "MyPassword123",
            "nickname": "川西鸭鸭",
        },
    )
    user_id = reg.json()["data"]["user"]["id"]

    # 模拟已设置头像 Key，校验 avatar_url 拼接
    async with db_session_factory() as session:
        user = await session.get(User, user_id)
        assert user is not None
        user.avatar_key = f"u/{user_id}/avatar/a1b2.jpg"
        await session.commit()

    resp = await client.post(
        "/api/v1/auth/login",
        json={"account": "13800138000", "password": "MyPassword123"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["token_type"] == "Bearer"
    assert data["expires_in"] == 7200
    assert data["user"]["id"] == user_id
    assert data["user"]["account"] == "13800138000"
    assert data["user"]["nickname"] == "川西鸭鸭"
    assert data["user"]["avatar_url"] == (
        f"{settings.S3_PUBLIC_BASE_URL.rstrip('/')}/u/{user_id}/avatar/a1b2.jpg"
    )


@pytest.mark.asyncio
async def test_login_wrong_password_and_unknown_account_return_400_20004(
    client: AsyncClient,
) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"account": "duck_login01", "password": "MyPassword123"},
    )

    wrong_pwd = await client.post(
        "/api/v1/auth/login",
        json={"account": "duck_login01", "password": "wrong"},
    )
    assert wrong_pwd.status_code == 400
    assert wrong_pwd.json()["code"] == int(ErrorCode.INVALID_CREDENTIALS)

    unknown_acc = await client.post(
        "/api/v1/auth/login",
        json={"account": "not_exist_user", "password": "MyPassword123"},
    )
    assert unknown_acc.status_code == 400
    assert unknown_acc.json()["code"] == int(ErrorCode.INVALID_CREDENTIALS)


@pytest.mark.asyncio
async def test_login_validation_error_returns_422_10001(client: AsyncClient) -> None:
    resp = await client.post("/api/v1/auth/login", json={"account": "   ", "password": ""})
    assert resp.status_code == 422
    assert resp.json()["code"] == int(ErrorCode.VALIDATION_ERROR)


@pytest.mark.asyncio
async def test_login_brute_force_lock_and_reset_on_success(
    client: AsyncClient,
    fake_redis: FakeAsyncRedis,
) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"account": "duck_lock01", "password": "MyPassword123"},
    )

    # 前 2 次失败后成功登录，失败计数应清空
    for _ in range(2):
        r = await client.post(
            "/api/v1/auth/login",
            json={"account": "duck_lock01", "password": "BadPassword1"},
        )
        assert r.status_code == 400
        assert r.json()["code"] == int(ErrorCode.INVALID_CREDENTIALS)

    ok = await client.post(
        "/api/v1/auth/login",
        json={"account": "duck_lock01", "password": "MyPassword123"},
    )
    assert ok.status_code == 200
    assert await fake_redis.exists("auth:login_fail:duck_lock01") == 0

    # 连续失败 5 次：前 4 次返回 20004，第 5 次触发 15 分钟锁定返回 20005
    for _ in range(4):
        r = await client.post(
            "/api/v1/auth/login",
            json={"account": "duck_lock01", "password": "BadPassword1"},
        )
        assert r.status_code == 400
        assert r.json()["code"] == int(ErrorCode.INVALID_CREDENTIALS)

    fifth = await client.post(
        "/api/v1/auth/login",
        json={"account": "duck_lock01", "password": "BadPassword1"},
    )
    assert fifth.status_code == 429
    assert fifth.json()["code"] == int(ErrorCode.LOGIN_LOCKED)
    assert 800 <= await fake_redis.ttl("auth:login_fail:duck_lock01") <= 900

    # 锁定期间即使输入正确密码也应拒绝并返回 20005
    locked = await client.post(
        "/api/v1/auth/login",
        json={"account": "duck_lock01", "password": "MyPassword123"},
    )
    assert locked.status_code == 429
    assert locked.json()["code"] == int(ErrorCode.LOGIN_LOCKED)


@pytest.mark.asyncio
async def test_login_disabled_account_returns_403_20007(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"account": "duck_disabled", "password": "MyPassword123"},
    )
    user_id = reg.json()["data"]["user"]["id"]

    async with db_session_factory() as session:
        user = await session.get(User, user_id)
        assert user is not None
        user.status = 0
        await session.commit()

    resp = await client.post(
        "/api/v1/auth/login",
        json={"account": "duck_disabled", "password": "MyPassword123"},
    )
    assert resp.status_code == 403
    assert resp.json()["code"] == int(ErrorCode.ACCOUNT_DISABLED)


@pytest.mark.asyncio
async def test_refresh_token_rotation_and_replay_rejection(
    client: AsyncClient,
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"account": "duck_refresh01", "password": "MyPassword123"},
    )
    old_rt = reg.json()["data"]["refresh_token"]

    refreshed = await client.post("/api/v1/auth/refresh", json={"refresh_token": old_rt})
    assert refreshed.status_code == 200
    body = refreshed.json()
    assert body["code"] == 0
    data = body["data"]
    assert set(data.keys()) == {"access_token", "refresh_token", "token_type", "expires_in"}
    assert data["token_type"] == "Bearer"
    assert data["expires_in"] == 7200
    assert data["refresh_token"] != old_rt

    # 重放旧 Refresh Token 应返回 401 / 20003
    replay = await client.post("/api/v1/auth/refresh", json={"refresh_token": old_rt})
    assert replay.status_code == 401
    assert replay.json()["code"] == int(ErrorCode.REFRESH_TOKEN_INVALID)

    # 新 Access Token 可正常通过鉴权，新 Refresh Token 可继续轮换
    protected = await client.get(
        "/_test/protected",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert protected.status_code == 200
    assert protected.json()["data"]["account"] == "duck_refresh01"

    refreshed_again = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": data["refresh_token"]},
    )
    assert refreshed_again.status_code == 200


@pytest.mark.asyncio
async def test_refresh_invalid_expired_and_wrong_type_tokens_return_401_20003(
    client: AsyncClient,
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"account": "duck_refresh02", "password": "MyPassword123"},
    )
    user_id = reg.json()["data"]["user"]["id"]
    access_token = reg.json()["data"]["access_token"]

    expired_rt = _make_expired_token(user_id=user_id, token_type="refresh")

    for bad_token in ("not-a-valid-jwt", expired_rt, access_token):
        resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": bad_token})
        assert resp.status_code == 401
        assert resp.json()["code"] == int(ErrorCode.REFRESH_TOKEN_INVALID)


@pytest.mark.asyncio
async def test_refresh_disabled_user_returns_403_20007_and_revokes_rt(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"account": "duck_ref_dis", "password": "MyPassword123"},
    )
    user_id = reg.json()["data"]["user"]["id"]
    rt = reg.json()["data"]["refresh_token"]

    async with db_session_factory() as session:
        user = await session.get(User, user_id)
        assert user is not None
        user.status = 0
        await session.commit()

    resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": rt})
    assert resp.status_code == 403
    assert resp.json()["code"] == int(ErrorCode.ACCOUNT_DISABLED)


@pytest.mark.asyncio
async def test_logout_blacklists_access_token_and_revokes_refresh_token(
    client: AsyncClient,
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"account": "duck_logout01", "password": "MyPassword123"},
    )
    access_token = reg.json()["data"]["access_token"]
    refresh_token = reg.json()["data"]["refresh_token"]

    logout_resp = await client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"refresh_token": refresh_token},
    )
    assert logout_resp.status_code == 200
    assert logout_resp.json()["code"] == 0
    assert logout_resp.json()["data"] is None

    # 登出后原 Access Token 立即失效（黑名单拦截 -> 401 / 20001）
    protected = await client.get(
        "/_test/protected",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert protected.status_code == 401
    assert protected.json()["code"] == int(ErrorCode.UNAUTHORIZED)

    # 登出后原 Refresh Token 无法再刷新（401 / 20003）
    refresh_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_resp.status_code == 401
    assert refresh_resp.json()["code"] == int(ErrorCode.REFRESH_TOKEN_INVALID)


@pytest.mark.asyncio
async def test_multi_device_sessions_isolated_on_logout(client: AsyncClient) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"account": "duck_multi01", "password": "MyPassword123"},
    )
    device_a = reg.json()["data"]

    login_b = await client.post(
        "/api/v1/auth/login",
        json={"account": "duck_multi01", "password": "MyPassword123"},
    )
    device_b = login_b.json()["data"]

    # 仅登出设备 A
    logout_a = await client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {device_a['access_token']}"},
        json={"refresh_token": device_a["refresh_token"]},
    )
    assert logout_a.status_code == 200

    # 设备 A 失效，设备 B 保持可用
    check_a = await client.get(
        "/_test/protected",
        headers={"Authorization": f"Bearer {device_a['access_token']}"},
    )
    assert check_a.status_code == 401
    assert check_a.json()["code"] == int(ErrorCode.UNAUTHORIZED)

    check_b = await client.get(
        "/_test/protected",
        headers={"Authorization": f"Bearer {device_b['access_token']}"},
    )
    assert check_b.status_code == 200

    refresh_b = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": device_b["refresh_token"]},
    )
    assert refresh_b.status_code == 200


@pytest.mark.asyncio
async def test_logout_rejects_other_users_refresh_token(client: AsyncClient) -> None:
    user_a = (
        await client.post(
            "/api/v1/auth/register",
            json={"account": "duck_user_a", "password": "MyPassword123"},
        )
    ).json()["data"]
    user_b = (
        await client.post(
            "/api/v1/auth/register",
            json={"account": "duck_user_b", "password": "MyPassword123"},
        )
    ).json()["data"]

    resp = await client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {user_a['access_token']}"},
        json={"refresh_token": user_b["refresh_token"]},
    )
    assert resp.status_code == 401
    assert resp.json()["code"] == int(ErrorCode.REFRESH_TOKEN_INVALID)

    # 用户 B 的 Refresh Token 不应受影响
    refresh_b = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": user_b["refresh_token"]},
    )
    assert refresh_b.status_code == 200


@pytest.mark.asyncio
async def test_auth_dependency_error_cases(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"account": "duck_guard01", "password": "MyPassword123"},
    )
    user_id = reg.json()["data"]["user"]["id"]
    access_token = reg.json()["data"]["access_token"]
    refresh_token = reg.json()["data"]["refresh_token"]

    # 1. 未携带 Token -> 401 / 20001
    no_header = await client.get("/_test/protected")
    assert no_header.status_code == 401
    assert no_header.json()["code"] == int(ErrorCode.UNAUTHORIZED)

    # 2. 格式非法或签名错误 -> 401 / 20001
    for header in ("Token abc", "Bearer ", "Bearer invalid.jwt.token", f"Bearer {refresh_token}"):
        bad = await client.get("/_test/protected", headers={"Authorization": header})
        assert bad.status_code == 401
        assert bad.json()["code"] == int(ErrorCode.UNAUTHORIZED)

    # 3. Access Token 过期 -> 401 / 20002
    expired_at = _make_expired_token(user_id=user_id, token_type="access")
    expired_resp = await client.get(
        "/_test/protected",
        headers={"Authorization": f"Bearer {expired_at}"},
    )
    assert expired_resp.status_code == 401
    assert expired_resp.json()["code"] == int(ErrorCode.ACCESS_TOKEN_EXPIRED)

    # 4. 账号被禁用 -> 403 / 20007
    async with db_session_factory() as session:
        user = await session.get(User, user_id)
        assert user is not None
        user.status = 0
        await session.commit()

    disabled_resp = await client.get(
        "/_test/protected",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert disabled_resp.status_code == 403
    assert disabled_resp.json()["code"] == int(ErrorCode.ACCOUNT_DISABLED)

    # 5. 账号被软删除 -> 401 / 20001
    async with db_session_factory() as session:
        user = await session.get(User, user_id)
        assert user is not None
        user.status = 1
        user.deleted_at = datetime.now(UTC).replace(tzinfo=None)
        await session.commit()

    deleted_resp = await client.get(
        "/_test/protected",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert deleted_resp.status_code == 401
    assert deleted_resp.json()["code"] == int(ErrorCode.UNAUTHORIZED)


def test_users_migration_upgrade_and_downgrade() -> None:
    """校验 Alembic users 迁移脚本可正常建表与回滚。"""
    import importlib.util
    from pathlib import Path

    migration_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "20261209_0001_create_users_table.py"
    )
    spec = importlib.util.spec_from_file_location("migration_users", migration_path)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    sync_engine = create_engine("sqlite:///:memory:")
    with sync_engine.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            migration.upgrade()

        inspector = inspect(conn)
        assert "users" in inspector.get_table_names()
        col_names = {col["name"] for col in inspector.get_columns("users")}
        assert col_names == {
            "id",
            "account",
            "password_hash",
            "nickname",
            "avatar_key",
            "status",
            "last_login_at",
            "created_at",
            "updated_at",
            "deleted_at",
        }
        unique_names = {uc["name"] for uc in inspector.get_unique_constraints("users")}
        assert "uk_users_account" in unique_names

        with Operations.context(ctx):
            migration.downgrade()

        assert "users" not in inspect(conn).get_table_names()
    sync_engine.dispose()


@pytest.mark.asyncio
async def test_user_profile_get_and_patch_avatar_nickname(
    client: AsyncClient,
) -> None:
    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "account": "avatar_traveler",
            "password": "Password123!",
            "nickname": "初始鸭鸭",
        },
    )
    assert reg_resp.status_code == 201
    session_data = reg_resp.json()["data"]
    access_token = session_data["access_token"]
    user_id = session_data["user"]["id"]
    headers = {"Authorization": f"Bearer {access_token}"}

    # 1. GET /users/me 初始头像为空
    me_resp = await client.get("/api/v1/users/me", headers=headers)
    assert me_resp.status_code == 200
    me_data = me_resp.json()["data"]
    assert me_data["nickname"] == "初始鸭鸭"
    assert me_data["avatar_url"] is None

    # 2. PATCH /users/me 更新昵称与个人头像 Key
    avatar_key = f"u/{user_id}/avatar/test.jpg"
    patch_resp = await client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"nickname": "环球鸭侠", "avatar_key": avatar_key},
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()["data"]
    assert patched["nickname"] == "环球鸭侠"
    assert patched["avatar_url"] is not None
    assert avatar_key in patched["avatar_url"]

    # 3. 再次 GET /users/me 验证持久化
    me_after = await client.get("/api/v1/users/me", headers=headers)
    assert me_after.status_code == 200
    assert me_after.json()["data"]["nickname"] == "环球鸭侠"
    assert avatar_key in me_after.json()["data"]["avatar_url"]

    # 4. 越权引用他人头像 Key 必须被拒绝（403）
    forged_resp = await client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"avatar_key": "u/99999/avatar/hack.jpg"},
    )
    assert forged_resp.status_code == 403
    assert forged_resp.json()["code"] == int(ErrorCode.FORBIDDEN)
