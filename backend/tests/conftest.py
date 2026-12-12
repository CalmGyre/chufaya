"""Pytest 全局夹具：隔离本地 .env 中的真实外部 API 密钥与调试开关，确保单测离线可重复。"""

from collections.abc import Generator

import pytest

from app.core.config import settings


@pytest.fixture(autouse=True)
def isolate_external_api_settings(monkeypatch: pytest.MonkeyPatch) -> Generator[None, None, None]:
    """默认在单测中关闭真实外部 API 调用与 DEBUG 态；具体用例可通过 monkeypatch/patch 显式启用。"""
    monkeypatch.setattr(settings, "APP_DEBUG", False)
    monkeypatch.setattr(settings, "AMAP_WEB_KEY", "")
    monkeypatch.setattr(settings, "QWEATHER_API_KEY", "")
    monkeypatch.setattr(settings, "LLM_API_KEY", "")
    monkeypatch.setattr(settings, "ASR_API_KEY", "")
    yield
