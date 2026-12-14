"""应用内自动更新检测与 APK 下载代理单元测试。"""

from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.v1 import app_update
from app.core.config import settings
from app.core.exceptions import ErrorCode
from app.main import create_app


@pytest.fixture
def test_app() -> FastAPI:
    return create_app()


@pytest_asyncio.fixture
async def client(test_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    async with AsyncClient(
        transport=ASGITransport(app=test_app),
        base_url="http://test",
    ) as async_client:
        yield async_client


def test_semver_comparison() -> None:
    assert app_update.parse_semver("v1.0.3") == (1, 0, 3)
    assert app_update.parse_semver("1.2.10-beta") == (1, 2, 10)
    assert app_update.is_newer_version("1.0.3", "1.0.2") is True
    assert app_update.is_newer_version("v1.0.3", "1.0.3") is False
    assert app_update.is_newer_version("1.0.2", "1.0.3") is False
    assert app_update.is_newer_version("1.0.3", None) is False


@pytest.mark.asyncio
async def test_latest_app_release_has_update_logic(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_fetch_latest(force_refresh: bool = False) -> dict:
        return {
            "tag_name": "v1.0.3",
            "version": "1.0.3",
            "release_name": "出发鸭 Android v1.0.3",
            "release_notes": "新增应用内自动更新功能",
            "apk_name": "chufaya-v1.0.3.apk",
            "apk_size": 3400000,
            "download_url": "/api/v1/app/download/v1.0.3",
            "github_download_url": "https://github.com/CalmGyre/chufaya/releases/download/v1.0.3/chufaya-v1.0.3.apk",
            "published_at": "2026-12-13T15:00:00Z",
        }

    monkeypatch.setattr(app_update, "_fetch_latest_release", fake_fetch_latest)

    resp_old = await client.get("/api/v1/app/latest", params={"current_version": "1.0.2"})
    assert resp_old.status_code == 200
    body_old = resp_old.json()["data"]
    assert body_old["has_update"] is True
    assert body_old["tag_name"] == "v1.0.3"
    assert body_old["download_url"] == "/api/v1/app/download/v1.0.3"

    resp_same = await client.get("/api/v1/app/latest", params={"current_version": "1.0.3"})
    assert resp_same.status_code == 200
    assert resp_same.json()["data"]["has_update"] is False


@pytest.mark.asyncio
async def test_download_apk_proxy_validation_and_cached_file(
    client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bad_resp = await client.get("/api/v1/app/download/v1.0.3..evil")
    assert bad_resp.status_code == 400
    assert bad_resp.json()["code"] == int(ErrorCode.VALIDATION_ERROR)

    monkeypatch.setattr(settings, "APP_UPDATE_APK_CACHE_DIR", str(tmp_path))
    cached_apk = tmp_path / "chufaya-v1.0.3.apk"
    cached_apk.write_bytes(b"PK" + b"\x00" * 120_000)

    ok_resp = await client.get("/api/v1/app/download/v1.0.3")
    assert ok_resp.status_code == 200
    assert ok_resp.headers["content-type"] == "application/vnd.android.package-archive"
    assert len(ok_resp.content) == 120_002


@pytest.mark.asyncio
async def test_download_latest_apk_proxy(
    client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_fetch_latest(force_refresh: bool = False) -> dict:
        return {
            "tag_name": "v1.0.5",
            "version": "1.0.5",
            "release_name": "出发鸭 Android v1.0.5",
            "release_notes": "正式固定签名，支持应用内平滑覆盖更新",
            "apk_name": "chufaya-v1.0.5.apk",
            "apk_size": 120_002,
            "download_url": "/api/v1/app/download/v1.0.5",
            "github_download_url": "https://github.com/CalmGyre/chufaya/releases/download/v1.0.5/chufaya-v1.0.5.apk",
            "published_at": "2026-12-14T15:00:00Z",
        }

    monkeypatch.setattr(app_update, "_fetch_latest_release", fake_fetch_latest)
    monkeypatch.setattr(settings, "APP_UPDATE_APK_CACHE_DIR", str(tmp_path))

    cached_apk = tmp_path / "chufaya-v1.0.5.apk"
    cached_apk.write_bytes(b"PK" + b"\x00" * 120_000)

    resp = await client.get("/api/v1/app/download/latest")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/vnd.android.package-archive"
    assert "chufaya-v1.0.5.apk" in resp.headers.get("content-disposition", "")
    assert len(resp.content) == 120_002
