"""安全模块：Argon2id 密码哈希与 JWT 双 Token 签发/校验。"""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import jwt
from pwdlib import PasswordHash

from app.core.config import settings
from app.core.exceptions import AppException, ErrorCode

password_hasher = PasswordHash.recommended()
# 预计算的虚拟 Argon2id 哈希，用于账号不存在时均衡登录耗时，防范计时枚举
DUMMY_PASSWORD_HASH: str = password_hasher.hash("chufaya-timing-equalizer-placeholder")


def hash_password(plain_password: str) -> str:
    """使用 Argon2id 对明文密码加随机盐哈希。"""
    return password_hasher.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """校验明文密码与 Argon2id 哈希是否匹配。"""
    try:
        return password_hasher.verify(plain_password, hashed_password)
    except Exception:  # noqa: BLE001
        return False


def create_access_token(user_id: int) -> tuple[str, str, int]:
    """签发 Access Token，返回 (token, jti, expires_in_seconds)。"""
    now = datetime.now(UTC)
    expires_in = settings.JWT_ACCESS_EXPIRE_MINUTES * 60
    jti = uuid4().hex
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "jti": jti,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=expires_in)).timestamp()),
    }
    token = jwt.encode(
        payload,
        settings.JWT_ACCESS_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    return token, jti, expires_in


def create_refresh_token(user_id: int) -> tuple[str, str, int]:
    """签发 Refresh Token，返回 (token, jti, expires_in_seconds)。"""
    now = datetime.now(UTC)
    expires_in = settings.JWT_REFRESH_EXPIRE_DAYS * 86400
    jti = uuid4().hex
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "jti": jti,
        "type": "refresh",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=expires_in)).timestamp()),
    }
    token = jwt.encode(
        payload,
        settings.JWT_REFRESH_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    return token, jti, expires_in


def decode_access_token(token: str) -> dict[str, Any]:
    """解析并校验 Access Token，过期抛出 20002，非法抛出 20001。"""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_ACCESS_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except jwt.ExpiredSignatureError as exc:
        raise AppException(
            code=ErrorCode.ACCESS_TOKEN_EXPIRED,
            message="登录凭证已过期，请刷新或重新登录",
            http_status=401,
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise AppException(
            code=ErrorCode.UNAUTHORIZED,
            message="无效的登录凭证，请重新登录",
            http_status=401,
        ) from exc

    if payload.get("type") != "access":
        raise AppException(
            code=ErrorCode.UNAUTHORIZED,
            message="令牌类型非法",
            http_status=401,
        )
    return payload


def decode_refresh_token(token: str) -> dict[str, Any]:
    """解析并校验 Refresh Token，非法或过期统一抛出 20003。"""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_REFRESH_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except jwt.InvalidTokenError as exc:
        raise AppException(
            code=ErrorCode.REFRESH_TOKEN_INVALID,
            message="刷新凭证无效或已过期，请重新登录",
            http_status=401,
        ) from exc

    if payload.get("type") != "refresh":
        raise AppException(
            code=ErrorCode.REFRESH_TOKEN_INVALID,
            message="刷新凭证类型非法",
            http_status=401,
        )
    return payload


def decode_refresh_token_ignore_exp(token: str) -> dict[str, Any] | None:
    """验签解析 Refresh Token（忽略过期），用于登出时幂等吊销对应会话。"""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_REFRESH_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
            options={"verify_exp": False},
        )
    except jwt.InvalidTokenError:
        return None
    if payload.get("type") != "refresh":
        return None
    return payload
