"""FastAPI 应用入口：生命周期管理、中间件、全局异常处理与健康检查。"""

import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import check_db_connection, close_db_engine
from app.core.exceptions import AppException, ErrorCode
from app.core.logging import request_id_ctx_var, setup_logging
from app.core.redis import check_redis_connection, close_redis, init_redis
from app.schemas.common import ApiResponse, HealthData, error_response, success_response
from app.services.explore_service import close_explore_http_client

setup_logging(debug=settings.APP_DEBUG)
logger = logging.getLogger(__name__)
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class RequestIDMiddleware:
    """纯 ASGI 中间件：为每个请求生成并透传 X-Request-ID，贯穿日志与统一响应信封。"""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming_id = ""
        for key, value in scope.get("headers", []):
            if key.lower() == b"x-request-id":
                incoming_id = value.decode("latin1").strip()
                break

        req_id = (
            incoming_id
            if incoming_id and REQUEST_ID_PATTERN.fullmatch(incoming_id)
            else f"req_{uuid4().hex[:12]}"
        )
        scope.setdefault("state", {})["request_id"] = req_id
        token = request_id_ctx_var.set(req_id)

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                has_header = any(k.lower() == b"x-request-id" for k, _ in headers)
                if not has_header:
                    headers.append((b"x-request-id", req_id.encode("latin1")))
                message["headers"] = headers
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            request_id_ctx_var.reset(token)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """应用启动与关闭生命周期钩子。"""
    logger.info("Starting %s v%s (env=%s)", settings.APP_NAME, settings.APP_VERSION, settings.APP_ENV)
    await init_redis()
    yield
    logger.info("Shutting down %s...", settings.APP_NAME)
    await close_explore_http_client()
    await close_redis()
    await close_db_engine()


def _get_request_id(request: Request) -> str:
    return getattr(request.state, "request_id", None) or request_id_ctx_var.get()


def _register_exception_handlers(app: FastAPI) -> None:
    """注册全局异常处理器，确保所有错误均输出统一 ApiResponse 结构。"""

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
        req_id = _get_request_id(request)
        payload = error_response(
            code=exc.code,
            message=exc.message,
            data=exc.data,
            request_id=req_id,
        )
        return JSONResponse(
            status_code=exc.http_status,
            content=payload.model_dump(),
            headers={"X-Request-ID": req_id},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        req_id = _get_request_id(request)
        errors = exc.errors()
        first_msg = "请求参数校验失败"
        if errors:
            loc = ".".join(str(part) for part in errors[0].get("loc", []))
            msg = errors[0].get("msg", "参数非法")
            first_msg = f"参数校验失败（{loc}）：{msg}" if loc else f"参数校验失败：{msg}"

        # 严禁回显 input / ctx，防止密码或 Refresh Token 明文泄露至 422 响应体
        sanitized_errors: list[dict[str, Any]] = [
            {
                "loc": err.get("loc"),
                "msg": err.get("msg"),
                "type": err.get("type"),
            }
            for err in errors
        ]

        payload = error_response(
            code=ErrorCode.VALIDATION_ERROR,
            message=first_msg,
            data={"errors": sanitized_errors} if settings.APP_DEBUG else None,
            request_id=req_id,
        )
        return JSONResponse(
            status_code=422,
            content=payload.model_dump(),
            headers={"X-Request-ID": req_id},
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        req_id = _get_request_id(request)
        status_to_code = {
            400: ErrorCode.VALIDATION_ERROR,
            401: ErrorCode.UNAUTHORIZED,
            403: ErrorCode.FORBIDDEN,
            404: ErrorCode.NOT_FOUND,
            409: ErrorCode.CONFLICT,
            429: ErrorCode.RATE_LIMITED,
        }
        err_code = status_to_code.get(
            exc.status_code,
            ErrorCode.INTERNAL_ERROR if exc.status_code >= 500 else ErrorCode.VALIDATION_ERROR,
        )
        message = str(exc.detail) if exc.detail else "请求失败"
        payload = error_response(code=err_code, message=message, request_id=req_id)
        return JSONResponse(
            status_code=exc.status_code,
            content=payload.model_dump(),
            headers={"X-Request-ID": req_id},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        req_id = _get_request_id(request)
        logger.exception("Unhandled exception on %s %s: %s", request.method, request.url.path, exc)
        payload = error_response(
            code=ErrorCode.INTERNAL_ERROR,
            message="服务器内部未知异常，请稍后重试",
            request_id=req_id,
        )
        return JSONResponse(
            status_code=500,
            content=payload.model_dump(),
            headers={"X-Request-ID": req_id},
        )


async def _collect_health_data() -> HealthData:
    mysql_ok = await check_db_connection()
    redis_ok = await check_redis_connection()
    overall = "ok" if (mysql_ok and redis_ok) else "degraded"
    return HealthData(
        status=overall,
        mysql="up" if mysql_ok else "down",
        redis="up" if redis_ok else "down",
        version=settings.APP_VERSION,
    )


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        debug=False,
        lifespan=lifespan,
        docs_url="/docs" if settings.APP_DEBUG else None,
        redoc_url="/redoc" if settings.APP_DEBUG else None,
        openapi_url="/openapi.json" if settings.APP_DEBUG else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestIDMiddleware)

    _register_exception_handlers(app)

    @app.get("/health", response_model=ApiResponse[HealthData], tags=["System"])
    async def health(request: Request) -> ApiResponse[HealthData]:
        """健康检查接口（返回统一 ApiResponse 包装，包含 MySQL 与 Redis 状态）。"""
        data = await _collect_health_data()
        return success_response(data=data, request_id=_get_request_id(request))

    @app.get("/healthz", response_model=HealthData, tags=["System"])
    async def healthz() -> HealthData:
        """运维探活接口（对齐 docs/API.md 3.8 节轻量化格式）。"""
        return await _collect_health_data()

    app.include_router(api_router, prefix=settings.API_V1_PREFIX)
    return app


app = create_app()
