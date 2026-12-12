"""Redis 7 异步客户端封装与生命周期管理。"""

import logging

from redis.asyncio import Redis

from app.core.config import settings

logger = logging.getLogger(__name__)

_redis_client: Redis | None = None


async def init_redis() -> Redis:
    """初始化全局异步 Redis 客户端实例。"""
    global _redis_client
    if _redis_client is None:
        _redis_client = Redis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
    return _redis_client


def get_redis() -> Redis:
    """获取当前 Redis 客户端实例（惰性初始化）。"""
    global _redis_client
    if _redis_client is None:
        _redis_client = Redis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
    return _redis_client


async def check_redis_connection() -> bool:
    """探测 Redis 连通性（用于健康检查接口）。"""
    try:
        client = get_redis()
        return bool(await client.ping())
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis health check failed: %s", exc)
        return False


async def close_redis() -> None:
    """应用关闭时关闭 Redis 连接池。"""
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None
