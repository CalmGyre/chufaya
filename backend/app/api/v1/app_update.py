"""应用版本检测与国内服务器 APK 缓存代理模块（/api/v1/app）。"""

import logging
import re
import time
import uuid
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.core.config import settings
from app.core.exceptions import AppException, ErrorCode
from app.core.rate_limit import rate_limit
from app.schemas.common import ApiResponse, success_response

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/app", tags=["AppUpdate"])

TAG_NAME_PATTERN = re.compile(r"^v\d+\.\d+\.\d+(?:[.-][A-Za-z0-9]+)?$")
MIN_VALID_APK_BYTES = 100_000

_release_cache: dict[str, Any] = {
    "fetched_at": 0.0,
    "data": None,
}


class AppReleaseInfo(BaseModel):
    """客户端版本更新元数据。"""

    tag_name: str
    version: str
    release_name: str
    release_notes: str
    apk_name: str
    apk_size: int
    download_url: str
    github_download_url: str
    published_at: str
    has_update: bool
    force_update: bool = False


def parse_semver(version_str: str) -> tuple[int, int, int]:
    """将 v1.0.3 / 1.0.3 解析为三段整数元组，忽略非数字后缀。"""
    cleaned = (version_str or "").strip().lstrip("vV")
    parts = cleaned.split(".")
    nums: list[int] = []
    for part in parts[:3]:
        m = re.match(r"^(\d+)", part.strip())
        nums.append(int(m.group(1)) if m else 0)
    while len(nums) < 3:
        nums.append(0)
    return (nums[0], nums[1], nums[2])


def is_newer_version(latest: str, current: str | None) -> bool:
    """判断 latest 是否严格高于 current。"""
    if not current or not current.strip():
        return False
    return parse_semver(latest) > parse_semver(current)


def _extract_release_payload(raw: dict[str, Any]) -> dict[str, Any]:
    tag_name = str(raw.get("tag_name") or "").strip()
    if not tag_name:
        raise ValueError("Missing tag_name in GitHub release payload")

    assets = raw.get("assets") or []
    apk_asset: dict[str, Any] | None = None
    for asset in assets:
        name = str(asset.get("name") or "")
        if name.lower().endswith(".apk"):
            apk_asset = asset
            break

    apk_name = str(apk_asset.get("name")) if apk_asset else f"chufaya-{tag_name}.apk"
    apk_size = int(apk_asset.get("size") or 0) if apk_asset else 0
    github_download_url = (
        str(apk_asset.get("browser_download_url"))
        if apk_asset and apk_asset.get("browser_download_url")
        else f"https://github.com/{settings.APP_UPDATE_GITHUB_REPO}/releases/download/{tag_name}/{apk_name}"
    )

    return {
        "tag_name": tag_name,
        "version": tag_name.lstrip("vV"),
        "release_name": str(raw.get("name") or f"出发鸭 {tag_name}"),
        "release_notes": str(raw.get("body") or "").strip(),
        "apk_name": apk_name,
        "apk_size": apk_size,
        "download_url": f"{settings.API_V1_PREFIX}/app/download/{tag_name}",
        "github_download_url": github_download_url,
        "published_at": str(raw.get("published_at") or ""),
    }


async def _fetch_latest_release(force_refresh: bool = False) -> dict[str, Any]:
    """拉取 GitHub Latest Release 并做短时内存缓存（网络抖动时回退旧缓存）。"""
    now = time.monotonic()
    cached_data = _release_cache.get("data")
    fetched_at = float(_release_cache.get("fetched_at") or 0.0)
    if (
        not force_refresh
        and cached_data is not None
        and (now - fetched_at) < settings.APP_UPDATE_CACHE_TTL_SECONDS
    ):
        return dict(cached_data)

    api_url = f"https://api.github.com/repos/{settings.APP_UPDATE_GITHUB_REPO}/releases/latest"
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            resp = await client.get(
                api_url,
                headers={
                    "Accept": "application/vnd.github+json",
                    "User-Agent": "chufaya-backend",
                },
            )
            resp.raise_for_status()
            parsed = _extract_release_payload(resp.json())
            _release_cache["data"] = parsed
            _release_cache["fetched_at"] = now
            return dict(parsed)
    except Exception as exc:
        logger.warning("Failed to fetch latest GitHub release: %s", exc)
        if cached_data is not None:
            return dict(cached_data)
        raise AppException(
            code=ErrorCode.INTERNAL_ERROR,
            message="暂时无法获取最新版本信息，请稍后重试",
            http_status=503,
        ) from exc


@router.get(
    "/latest",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[AppReleaseInfo],
    summary="检测 Android 客户端最新版本",
    dependencies=[Depends(rate_limit(scope="app:latest", max_requests=30, window_seconds=60))],
)
async def get_latest_app_release(
    request: Request,
    current_version: str | None = Query(default=None, description="当前客户端版本号，如 1.0.2"),
    refresh: bool = Query(default=False, description="是否跳过服务端缓存强制刷新"),
) -> ApiResponse[AppReleaseInfo]:
    release = await _fetch_latest_release(force_refresh=refresh)
    info = AppReleaseInfo(
        **release,
        has_update=is_newer_version(release["version"], current_version),
        force_update=False,
    )
    return success_response(
        data=info,
        request_id=getattr(request.state, "request_id", None),
    )


async def _serve_cached_or_proxy_apk(
    tag_name: str,
    apk_filename: str,
    *,
    force_refresh: bool = False,
) -> FileResponse:
    cache_dir = Path(settings.APP_UPDATE_APK_CACHE_DIR)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / apk_filename

    if not force_refresh and cache_path.is_file() and cache_path.stat().st_size >= MIN_VALID_APK_BYTES:
        return FileResponse(
            path=cache_path,
            media_type="application/vnd.android.package-archive",
            filename=apk_filename,
        )

    github_direct_url = (
        f"https://github.com/{settings.APP_UPDATE_GITHUB_REPO}"
        f"/releases/download/{tag_name}/{apk_filename}"
    )
    candidate_urls = [github_direct_url] + [
        f"{prefix.rstrip('/')}/{github_direct_url}"
        for prefix in settings.APP_UPDATE_MIRROR_PREFIXES
        if prefix.strip()
    ]

    tmp_path = cache_dir / f"{apk_filename}.{uuid.uuid4().hex}.part"

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(connect=10.0, read=120.0, write=10.0, pool=10.0),
        follow_redirects=True,
    ) as client:
        for url in candidate_urls:
            try:
                async with client.stream(
                    "GET",
                    url,
                    headers={"User-Agent": "chufaya-backend"},
                ) as resp:
                    if resp.status_code != 200:
                        raise RuntimeError(f"HTTP {resp.status_code}")
                    total_bytes = 0
                    with tmp_path.open("wb") as fp:
                        async for chunk in resp.aiter_bytes(chunk_size=65536):
                            if chunk:
                                fp.write(chunk)
                                total_bytes += len(chunk)
                    if total_bytes < MIN_VALID_APK_BYTES:
                        raise RuntimeError(f"Downloaded file too small ({total_bytes} bytes)")

                tmp_path.replace(cache_path)
                return FileResponse(
                    path=cache_path,
                    media_type="application/vnd.android.package-archive",
                    filename=apk_filename,
                )
            except (httpx.HTTPError, OSError, RuntimeError) as exc:
                logger.warning("APK mirror download failed (%s): %s", url, exc)
                if tmp_path.exists():
                    tmp_path.unlink(missing_ok=True)

    raise AppException(
        code=ErrorCode.INTERNAL_ERROR,
        message="安装包暂时拉取失败，请稍后重试或前往 Releases 页面下载",
        http_status=502,
    )


@router.get(
    "/download/latest",
    status_code=status.HTTP_200_OK,
    summary="通过国内服务器直接下载最新版 Android APK（无需打开 GitHub）",
    dependencies=[Depends(rate_limit(scope="app:download", max_requests=15, window_seconds=300))],
)
async def download_latest_apk_proxy(
    refresh: bool = Query(default=False, description="是否强制刷新版本信息与服务端 APK 缓存"),
) -> FileResponse:
    release = await _fetch_latest_release(force_refresh=refresh)
    tag_name = str(release["tag_name"])
    raw_name = str(release.get("apk_name") or "")
    apk_filename = (
        raw_name
        if raw_name.endswith(".apk") and "/" not in raw_name and "\\" not in raw_name
        else f"chufaya-{tag_name}.apk"
    )
    return await _serve_cached_or_proxy_apk(tag_name, apk_filename, force_refresh=refresh)


@router.get(
    "/download/{tag_name}",
    status_code=status.HTTP_200_OK,
    summary="通过国内服务器缓存代理下载指定版本 APK",
    dependencies=[Depends(rate_limit(scope="app:download", max_requests=15, window_seconds=300))],
)
async def download_apk_proxy(
    tag_name: str,
    refresh: bool = Query(default=False, description="是否跳过本地缓存重新拉取安装包"),
) -> FileResponse:
    if not TAG_NAME_PATTERN.fullmatch(tag_name):
        raise AppException(
            code=ErrorCode.VALIDATION_ERROR,
            message="版本号格式非法",
            http_status=400,
        )

    cached_meta = _release_cache.get("data")
    apk_filename = (
        str(cached_meta.get("apk_name"))
        if isinstance(cached_meta, dict)
        and cached_meta.get("tag_name") == tag_name
        and str(cached_meta.get("apk_name") or "").endswith(".apk")
        and "/" not in str(cached_meta.get("apk_name") or "")
        and "\\" not in str(cached_meta.get("apk_name") or "")
        else f"chufaya-{tag_name}.apk"
    )
    return await _serve_cached_or_proxy_apk(tag_name, apk_filename, force_refresh=refresh)
