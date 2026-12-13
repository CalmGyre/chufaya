"""账号与认证模块请求/响应 Schema（严格对齐 docs/API.md 3.1 节）。"""

import re

from pydantic import BaseModel, Field, field_validator
from pydantic_core import PydanticCustomError

ACCOUNT_PATTERN = re.compile(r"^[A-Za-z0-9_]{4,32}$")


class RegisterRequest(BaseModel):
    """账号密码注册请求体（POST /api/v1/auth/register）。"""

    account: str = Field(
        ...,
        min_length=4,
        max_length=32,
        description="登录账号，4~32 位字母/数字/下划线/手机号",
    )
    password: str = Field(
        ...,
        min_length=8,
        max_length=32,
        description="登录密码，8~32 位",
    )
    nickname: str | None = Field(
        default=None,
        max_length=50,
        description="用户昵称（选填，不传时默认生成 出发鸭用户_XXXX）",
    )

    @field_validator("account")
    @classmethod
    def validate_account(cls, value: str) -> str:
        if not ACCOUNT_PATTERN.fullmatch(value):
            raise PydanticCustomError(
                "account_format",
                "账号仅支持 4~32 位字母、数字或下划线",
            )
        return value

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not value.strip():
            raise PydanticCustomError(
                "password_blank",
                "密码不能全为空白字符",
            )
        return value

    @field_validator("nickname")
    @classmethod
    def validate_nickname(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            return None
        if len(stripped) > 50:
            raise PydanticCustomError(
                "nickname_too_long",
                "昵称长度不能超过 50 个字符",
            )
        return stripped


class LoginRequest(BaseModel):
    """账号密码登录请求体（POST /api/v1/auth/login）。"""

    account: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="登录账号",
    )
    password: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="登录密码",
    )

    @field_validator("account")
    @classmethod
    def validate_account_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise PydanticCustomError(
                "account_blank",
                "账号不能为空",
            )
        return stripped


class RefreshTokenRequest(BaseModel):
    """刷新令牌请求体（POST /api/v1/auth/refresh）。"""

    refresh_token: str = Field(
        ...,
        min_length=1,
        description="有效的 Refresh Token",
    )

    @field_validator("refresh_token")
    @classmethod
    def validate_refresh_token(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise PydanticCustomError(
                "refresh_token_blank",
                "refresh_token 不能为空",
            )
        return stripped


class LogoutRequest(BaseModel):
    """退出登录请求体（POST /api/v1/auth/logout）。"""

    refresh_token: str = Field(
        ...,
        min_length=1,
        description="当前会话对应的 Refresh Token",
    )

    @field_validator("refresh_token")
    @classmethod
    def validate_refresh_token(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise PydanticCustomError(
                "refresh_token_blank",
                "refresh_token 不能为空",
            )
        return stripped


class UserProfile(BaseModel):
    """认证响应中的基础用户信息。"""

    id: int
    account: str
    nickname: str
    avatar_url: str | None = None


class UpdateProfileRequest(BaseModel):
    """个人资料更新请求体（PATCH /api/v1/users/me）。"""

    nickname: str | None = Field(default=None, max_length=50, description="用户昵称")
    avatar_key: str | None = Field(default=None, max_length=255, description="头像对象存储 Key")

    @field_validator("nickname")
    @classmethod
    def validate_nickname(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise PydanticCustomError("nickname_blank", "昵称不能为空")
        if len(stripped) > 50:
            raise PydanticCustomError("nickname_too_long", "昵称长度不能超过 50 个字符")
        return stripped

    @field_validator("avatar_key")
    @classmethod
    def validate_avatar_key(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class TokenPair(BaseModel):
    """双 Token 响应体（POST /api/v1/auth/refresh）。"""

    access_token: str
    refresh_token: str
    token_type: str = Field(default="Bearer")
    expires_in: int


class AuthSessionData(TokenPair):
    """注册与登录响应体（POST /api/v1/auth/register & /login）。"""

    user: UserProfile
