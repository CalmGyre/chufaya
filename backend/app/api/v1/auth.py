"""认证模块路由控制器（/api/v1/auth）。"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_token_payload, get_current_user, get_redis_client
from app.core.database import get_db
from app.core.rate_limit import rate_limit
from app.models.user import User
from app.schemas.auth import (
    AuthSessionData,
    LoginRequest,
    LogoutRequest,
    RefreshTokenRequest,
    RegisterRequest,
    TokenPair,
)
from app.schemas.common import ApiResponse, success_response
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])


def _get_auth_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
) -> AuthService:
    return AuthService(db=db, redis_client=redis_client)


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[AuthSessionData],
    summary="账号密码注册并登录",
    dependencies=[Depends(rate_limit(scope="auth_register", max_requests=30, window_seconds=60))],
)
async def register(
    payload: RegisterRequest,
    request: Request,
    service: Annotated[AuthService, Depends(_get_auth_service)],
) -> ApiResponse[AuthSessionData]:
    data = await service.register(payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.post(
    "/login",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[AuthSessionData],
    summary="账号密码登录",
    dependencies=[Depends(rate_limit(scope="auth_login", max_requests=60, window_seconds=60))],
)
async def login(
    payload: LoginRequest,
    request: Request,
    service: Annotated[AuthService, Depends(_get_auth_service)],
) -> ApiResponse[AuthSessionData]:
    data = await service.login(payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.post(
    "/refresh",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[TokenPair],
    summary="刷新 Access Token（含 Refresh Token 轮换）",
    dependencies=[Depends(rate_limit(scope="auth_refresh", max_requests=60, window_seconds=60))],
)
async def refresh_token(
    payload: RefreshTokenRequest,
    request: Request,
    service: Annotated[AuthService, Depends(_get_auth_service)],
) -> ApiResponse[TokenPair]:
    data = await service.refresh(payload)
    return success_response(data=data, request_id=getattr(request.state, "request_id", None))


@router.post(
    "/logout",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[None],
    summary="退出登录（吊销当前会话 Token）",
)
async def logout(
    payload: LogoutRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    token_payload: Annotated[dict[str, Any], Depends(get_current_token_payload)],
    service: Annotated[AuthService, Depends(_get_auth_service)],
) -> ApiResponse[None]:
    await service.logout(
        current_user=current_user,
        access_token_payload=token_payload,
        payload=payload,
    )
    return success_response(data=None, request_id=getattr(request.state, "request_id", None))
