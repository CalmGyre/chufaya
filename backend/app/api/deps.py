"""FastAPI 公共依赖注入（数据库会话、Redis 与当前登录用户鉴权）。"""

import logging
from typing import Annotated, Any

from fastapi import Depends, Header
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import AppException, ErrorCode
from app.core.redis import get_redis
from app.core.security import decode_access_token
from app.models.user import User

logger = logging.getLogger(__name__)


def get_redis_client() -> Redis:
    """提供异步 Redis 客户端依赖。"""
    return get_redis()


async def get_current_token_payload(
    redis_client: Annotated[Redis, Depends(get_redis_client)],
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> dict[str, Any]:
    """解析并校验 Bearer Access Token 及其主动登出黑名单状态。"""
    if not authorization:
        raise AppException(
            code=ErrorCode.UNAUTHORIZED,
            message="请先登录",
            http_status=401,
        )

    scheme, _, raw_token = authorization.partition(" ")
    token = raw_token.strip()
    if scheme.lower() != "bearer" or not token:
        raise AppException(
            code=ErrorCode.UNAUTHORIZED,
            message="无效的登录凭证格式",
            http_status=401,
        )

    payload = decode_access_token(token)
    jti = payload.get("jti")
    sub = payload.get("sub")
    if not jti or not sub:
        raise AppException(
            code=ErrorCode.UNAUTHORIZED,
            message="无效的登录凭证",
            http_status=401,
        )

    try:
        int(sub)
    except (TypeError, ValueError) as exc:
        raise AppException(
            code=ErrorCode.UNAUTHORIZED,
            message="无效的登录凭证",
            http_status=401,
        ) from exc

    # 校验 Access Token 是否在主动登出黑名单中
    try:
        is_blacklisted = await redis_client.exists(f"auth:bl:{jti}")
    except Exception as exc:
        logger.error("Redis blacklist check failed (%s)", type(exc).__name__)
        if settings.APP_ENV.lower() not in {"development", "dev", "test", "testing"}:
            raise AppException(
                code=ErrorCode.INTERNAL_ERROR,
                message="认证服务暂不可用，请稍后重试",
                http_status=503,
            ) from exc
        is_blacklisted = 0
    if is_blacklisted:
        raise AppException(
            code=ErrorCode.UNAUTHORIZED,
            message="登录凭证已失效，请重新登录",
            http_status=401,
        )

    return payload


async def get_current_user(
    db: Annotated[AsyncSession, Depends(get_db)],
    token_payload: Annotated[dict[str, Any], Depends(get_current_token_payload)],
) -> User:
    """根据已验签 Access Token 加载当前有效用户。"""
    user_id = int(token_payload["sub"])
    stmt = select(User).where(User.id == user_id, User.deleted_at.is_(None))
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if user is None:
        raise AppException(
            code=ErrorCode.UNAUTHORIZED,
            message="用户不存在或已注销",
            http_status=401,
        )
    if user.status != 1:
        raise AppException(
            code=ErrorCode.ACCOUNT_DISABLED,
            message="账号已被禁用，请联系管理员",
            http_status=403,
        )
    return user


async def get_optional_current_user(
    db: Annotated[AsyncSession, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> User | None:
    """可选登录态依赖：游客免登录可访问公开探索接口，携带有效 Token 时自动融合个人数据。"""
    if not authorization:
        return None
    try:
        payload = await get_current_token_payload(
            redis_client=redis_client,
            authorization=authorization,
        )
        return await get_current_user(db=db, token_payload=payload)
    except AppException:
        return None
