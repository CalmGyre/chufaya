"""认证与账号业务服务层（注册、登录、Token 轮换刷新、安全登出）。"""

import logging
import secrets
import string
from datetime import UTC, datetime
from typing import Any

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException, ErrorCode
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    decode_refresh_token_ignore_exp,
    hash_password,
    verify_password,
)
from app.core.storage import storage_client
from app.models.user import User
from app.schemas.auth import (
    AuthSessionData,
    LoginRequest,
    LogoutRequest,
    RefreshTokenRequest,
    RegisterRequest,
    TokenPair,
    UserProfile,
)

REFRESH_TOKEN_KEY_PREFIX = "auth:rt"
ACCESS_BLACKLIST_KEY_PREFIX = "auth:bl"
LOGIN_FAIL_KEY_PREFIX = "auth:login_fail"

LOGIN_MAX_FAILURES = 5
LOGIN_LOCK_TTL_SECONDS = 15 * 60
DEFAULT_NICKNAME_PREFIX = "出发鸭用户_"
DEFAULT_NICKNAME_ALPHABET = string.ascii_uppercase + string.digits


def _utcnow_naive() -> datetime:
    """返回无时区信息的 UTC 当前时间（对齐 MySQL DATETIME 存 UTC 约定）。"""
    return datetime.now(UTC).replace(tzinfo=None)


def _generate_default_nickname() -> str:
    """生成默认昵称：出发鸭用户_XXXX。"""
    suffix = "".join(secrets.choice(DEFAULT_NICKNAME_ALPHABET) for _ in range(4))
    return f"{DEFAULT_NICKNAME_PREFIX}{suffix}"


def _rt_redis_key(user_id: int, jti: str) -> str:
    return f"{REFRESH_TOKEN_KEY_PREFIX}:{user_id}:{jti}"


def _bl_redis_key(jti: str) -> str:
    return f"{ACCESS_BLACKLIST_KEY_PREFIX}:{jti}"


logger = logging.getLogger(__name__)


def _login_fail_redis_key(account: str) -> str:
    # 统一转小写，消除 MySQL utf8mb4_0900_ai_ci 大小写不敏感与 Redis Key 大小写敏感的差异
    return f"{LOGIN_FAIL_KEY_PREFIX}:{account.strip().lower()}"


def _build_user_profile(user: User) -> UserProfile:
    return UserProfile(
        id=user.id,
        account=user.account,
        nickname=user.nickname,
        avatar_url=storage_client.build_public_url(user.avatar_key),
    )


class AuthService:
    """账号注册、登录与双 Token 会话管理服务。"""

    def __init__(self, db: AsyncSession, redis_client: Redis) -> None:
        self.db = db
        self.redis = redis_client

    async def _issue_token_pair(self, user_id: int) -> TokenPair:
        """签发 Access/Refresh 双 Token 并将 Refresh Token jti 写入 Redis 白名单。"""
        access_token, _, access_expires_in = create_access_token(user_id)
        refresh_token, refresh_jti, refresh_expires_in = create_refresh_token(user_id)
        try:
            await self.redis.set(
                _rt_redis_key(user_id, refresh_jti),
                "1",
                ex=refresh_expires_in,
            )
        except Exception as exc:
            logger.error("Failed to store refresh token in Redis (%s)", type(exc).__name__)
            raise AppException(
                code=ErrorCode.INTERNAL_ERROR,
                message="会话服务暂不可用，请稍后重试",
                http_status=503,
            ) from exc
        return TokenPair(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="Bearer",
            expires_in=access_expires_in,
        )

    async def _record_login_failure(self, account: str) -> int:
        """记录单次登录失败计数（15 分钟窗口内连续失败 5 次触发临时锁定）。"""
        key = _login_fail_redis_key(account)
        try:
            fail_count = int(await self.redis.incr(key))
            ttl = await self.redis.ttl(key)
            if fail_count == 1 or fail_count >= LOGIN_MAX_FAILURES or ttl == -1:
                await self.redis.expire(key, LOGIN_LOCK_TTL_SECONDS)
            return fail_count
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to record login failure in Redis (%s)", type(exc).__name__)
            return 1

    async def register(self, payload: RegisterRequest) -> AuthSessionData:
        """账号密码注册并直接登录返回双 Token 与基础用户信息。"""
        existing_stmt = select(User.id).where(User.account == payload.account)
        existing_id = (await self.db.execute(existing_stmt)).scalar_one_or_none()
        if existing_id is not None:
            raise AppException(
                code=ErrorCode.ACCOUNT_ALREADY_EXISTS,
                message="该账号已注册",
                http_status=409,
            )

        now = _utcnow_naive()
        user = User(
            account=payload.account,
            password_hash=hash_password(payload.password),
            nickname=payload.nickname or _generate_default_nickname(),
            status=1,
            last_login_at=now,
        )
        self.db.add(user)
        try:
            await self.db.commit()
        except IntegrityError as exc:
            await self.db.rollback()
            raise AppException(
                code=ErrorCode.ACCOUNT_ALREADY_EXISTS,
                message="该账号已注册",
                http_status=409,
            ) from exc

        await self.db.refresh(user)
        tokens = await self._issue_token_pair(user.id)
        return AuthSessionData(
            **tokens.model_dump(),
            user=_build_user_profile(user),
        )

    async def login(self, payload: LoginRequest) -> AuthSessionData:
        """账号密码登录（含防爆破锁定、Argon2id 校验、状态检查与多端会话签发）。"""
        fail_key = _login_fail_redis_key(payload.account)
        try:
            raw_fail_count = await self.redis.get(fail_key)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to read login lock state from Redis (%s)", type(exc).__name__)
            raw_fail_count = None
        if raw_fail_count is not None and int(raw_fail_count) >= LOGIN_MAX_FAILURES:
            raise AppException(
                code=ErrorCode.LOGIN_LOCKED,
                message="登录失败次数过多，账号临时锁定 15 分钟",
                http_status=429,
            )

        stmt = select(User).where(User.account == payload.account, User.deleted_at.is_(None))
        user = (await self.db.execute(stmt)).scalar_one_or_none()

        # 账号不存在时同样执行一次虚拟 Argon2id 校验，均衡响应耗时防止计时枚举
        password_ok = (
            verify_password(payload.password, user.password_hash)
            if user is not None
            else (verify_password(payload.password, DUMMY_PASSWORD_HASH) and False)
        )
        if user is None or not password_ok:
            fail_count = await self._record_login_failure(payload.account)
            if fail_count >= LOGIN_MAX_FAILURES:
                raise AppException(
                    code=ErrorCode.LOGIN_LOCKED,
                    message="登录失败次数过多，账号临时锁定 15 分钟",
                    http_status=429,
                )
            raise AppException(
                code=ErrorCode.INVALID_CREDENTIALS,
                message="账号或密码错误",
                http_status=400,
            )

        if user.status != 1:
            raise AppException(
                code=ErrorCode.ACCOUNT_DISABLED,
                message="账号已被禁用，请联系管理员",
                http_status=403,
            )

        await self.redis.delete(fail_key)
        user.last_login_at = _utcnow_naive()
        await self.db.commit()
        await self.db.refresh(user)

        tokens = await self._issue_token_pair(user.id)
        return AuthSessionData(
            **tokens.model_dump(),
            user=_build_user_profile(user),
        )

    async def refresh(self, payload: RefreshTokenRequest) -> TokenPair:
        """校验 Refresh Token 并执行一次性轮换（Rotation）。"""
        rt_payload = decode_refresh_token(payload.refresh_token)
        raw_sub = rt_payload.get("sub")
        old_jti = rt_payload.get("jti")
        if not raw_sub or not old_jti:
            raise AppException(
                code=ErrorCode.REFRESH_TOKEN_INVALID,
                message="刷新凭证无效或已过期，请重新登录",
                http_status=401,
            )

        try:
            user_id = int(raw_sub)
        except (TypeError, ValueError) as exc:
            raise AppException(
                code=ErrorCode.REFRESH_TOKEN_INVALID,
                message="刷新凭证无效或已过期，请重新登录",
                http_status=401,
            ) from exc

        old_rt_key = _rt_redis_key(user_id, str(old_jti))
        if not await self.redis.exists(old_rt_key):
            raise AppException(
                code=ErrorCode.REFRESH_TOKEN_INVALID,
                message="刷新凭证无效、已过期或已登出，请重新登录",
                http_status=401,
            )

        stmt = select(User).where(User.id == user_id, User.deleted_at.is_(None))
        user = (await self.db.execute(stmt)).scalar_one_or_none()
        if user is None:
            await self.redis.delete(old_rt_key)
            raise AppException(
                code=ErrorCode.REFRESH_TOKEN_INVALID,
                message="用户不存在或已注销，请重新登录",
                http_status=401,
            )
        if user.status != 1:
            await self.redis.delete(old_rt_key)
            raise AppException(
                code=ErrorCode.ACCOUNT_DISABLED,
                message="账号已被禁用，请联系管理员",
                http_status=403,
            )

        # 原子消费旧 Refresh Token，防止并发重放
        deleted = await self.redis.delete(old_rt_key)
        if not deleted:
            raise AppException(
                code=ErrorCode.REFRESH_TOKEN_INVALID,
                message="刷新凭证已失效，请重新登录",
                http_status=401,
            )

        return await self._issue_token_pair(user.id)

    async def logout(
        self,
        current_user: User,
        access_token_payload: dict[str, Any],
        payload: LogoutRequest,
    ) -> None:
        """退出当前会话：吊销对应 Refresh Token 并将当前 Access Token 加入短时黑名单。"""
        rt_payload = decode_refresh_token_ignore_exp(payload.refresh_token)
        if rt_payload is not None:
            rt_sub = rt_payload.get("sub")
            rt_jti = rt_payload.get("jti")
            if rt_sub is not None and str(rt_sub) != str(current_user.id):
                raise AppException(
                    code=ErrorCode.REFRESH_TOKEN_INVALID,
                    message="刷新凭证与当前登录账号不匹配",
                    http_status=401,
                )
            if rt_jti:
                await self.redis.delete(_rt_redis_key(current_user.id, str(rt_jti)))

        access_jti = access_token_payload.get("jti")
        access_exp = access_token_payload.get("exp")
        if access_jti and access_exp is not None:
            remaining_ttl = int(access_exp) - int(datetime.now(UTC).timestamp())
            if remaining_ttl > 0:
                await self.redis.set(_bl_redis_key(str(access_jti)), "1", ex=remaining_ttl)
