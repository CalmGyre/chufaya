"""骨架基础测试：健康检查、统一响应包装、Request-ID 与全局异常处理。"""

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.exceptions import AppException, ErrorCode
from app.main import create_app


@pytest.mark.asyncio
async def test_health_endpoint_returns_unified_response() -> None:
    app = create_app()
    with (
        patch("app.main.check_db_connection", new=AsyncMock(return_value=True)),
        patch("app.main.check_redis_connection", new=AsyncMock(return_value=True)),
    ):
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            resp = await client.get("/health")

    assert resp.status_code == 200
    assert resp.headers.get("X-Request-ID", "").startswith("req_")
    body = resp.json()
    assert body["code"] == 0
    assert body["message"] == "ok"
    assert body["request_id"] == resp.headers["X-Request-ID"]
    assert body["data"] == {
        "status": "ok",
        "mysql": "up",
        "redis": "up",
        "version": "1.0.0",
    }


@pytest.mark.asyncio
async def test_healthz_endpoint_degraded_when_infra_down() -> None:
    app = create_app()
    with (
        patch("app.main.check_db_connection", new=AsyncMock(return_value=False)),
        patch("app.main.check_redis_connection", new=AsyncMock(return_value=False)),
    ):
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            resp = await client.get("/healthz")

    assert resp.status_code == 200
    assert resp.json() == {
        "status": "degraded",
        "mysql": "down",
        "redis": "down",
        "version": "1.0.0",
    }


@pytest.mark.asyncio
async def test_global_exception_handlers_wrap_errors() -> None:
    app = create_app()

    @app.get("/_test/biz-error")
    async def trigger_biz_error() -> None:
        raise AppException(
            code=ErrorCode.ACCESS_TOKEN_EXPIRED,
            message="登录凭证已过期",
            http_status=401,
        )

    @app.get("/_test/crash")
    async def trigger_crash() -> None:
        raise RuntimeError("boom")

    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
    ) as client:
        r_404 = await client.get("/api/v1/does-not-exist")
        r_biz = await client.get("/_test/biz-error")
        r_500 = await client.get("/_test/crash")

    assert r_404.status_code == 404
    assert r_404.json()["code"] == int(ErrorCode.NOT_FOUND)

    assert r_biz.status_code == 401
    assert r_biz.json()["code"] == int(ErrorCode.ACCESS_TOKEN_EXPIRED)
    assert r_biz.json()["message"] == "登录凭证已过期"

    assert r_500.status_code == 500
    assert r_500.json()["code"] == int(ErrorCode.INTERNAL_ERROR)
    assert r_500.json()["request_id"].startswith("req_")
