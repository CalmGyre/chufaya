"""基于 Redis 的轻量接口限流依赖（防爆破、防刷接口与上游放大 DoS）。"""

import logging
from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import Depends, Request
from redis.asyncio import Redis

from app.api.deps import get_redis_client
from app.core.exceptions import AppException, ErrorCode

logger = logging.getLogger(__name__)


def _extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    if forwarded:
        return forwarded[:64]
    real_ip = request.headers.get("X-Real-IP", "").strip()
    if real_ip:
        return real_ip[:64]
    if request.client and request.client.host:
        return request.client.host[:64]
    return "unknown"


def rate_limit(
    *,
    scope: str,
    max_requests: int,
    window_seconds: int = 60,
) -> Callable[..., Coroutine[Any, Any, None]]:
    """构造 FastAPI 路由级 IP 限流依赖。"""

    async def _dependency(
        request: Request,
        redis_client: Annotated[Redis, Depends(get_redis_client)],
    ) -> None:
        client_ip = _extract_client_ip(request)
        key = f"rl:{scope}:{client_ip}"
        try:
            count = int(await redis_client.incr(key))
            if count == 1:
                await redis_client.expire(key, window_seconds)
            else:
                ttl = await redis_client.ttl(key)
                if ttl == -1:
                    await redis_client.expire(key, window_seconds)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Rate limit check degraded for %s: %s", scope, type(exc).__name__)
            return

        if count > max_requests:
            raise AppException(
                code=ErrorCode.RATE_LIMITED,
                message="请求过于频繁，请稍后再试",
                http_status=429,
            )

    return _dependency
