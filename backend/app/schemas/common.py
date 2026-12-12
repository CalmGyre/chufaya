"""统一响应体包装与分页公共 Schema（严格对齐 docs/API.md）。"""

from datetime import UTC, datetime, timedelta, timezone
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

from app.core.exceptions import ErrorCode
from app.core.logging import request_id_ctx_var

T = TypeVar("T")

CN_TIMEZONE = timezone(timedelta(hours=8))


def format_cn_datetime(dt: datetime | None) -> str | None:
    """将数据库 UTC datetime 转换为东八区 ISO 8601 字符串。"""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(CN_TIMEZONE).isoformat(timespec="seconds")


class ApiResponse(BaseModel, Generic[T]):
    """全局统一响应信封。"""

    code: int = Field(default=int(ErrorCode.OK), description="业务状态码，0 表示成功")
    message: str = Field(default="ok", description="可读状态提示")
    data: T | None = Field(default=None, description="业务数据载荷")
    request_id: str = Field(default="-", description="请求链路追踪 ID")


class PageData(BaseModel, Generic[T]):
    """统一分页数据结构。"""

    items: list[T] = Field(default_factory=list, description="当前页数据列表")
    page: int = Field(default=1, ge=1, description="当前页码")
    page_size: int = Field(default=20, ge=1, le=100, description="每页数量")
    total: int = Field(default=0, ge=0, description="总记录数")
    has_more: bool = Field(default=False, description="是否还有下一页")


class HealthData(BaseModel):
    """健康检查响应载荷。"""

    status: str = Field(description="服务总体状态：ok 或 degraded")
    mysql: str = Field(description="MySQL 连通状态：up 或 down")
    redis: str = Field(description="Redis 连通状态：up 或 down")
    version: str = Field(description="当前服务版本号")


def success_response(
    data: T | None = None,
    message: str = "ok",
    request_id: str | None = None,
) -> ApiResponse[T]:
    """构造标准成功响应。"""
    return ApiResponse(
        code=int(ErrorCode.OK),
        message=message,
        data=data,
        request_id=request_id or request_id_ctx_var.get(),
    )


def error_response(
    code: int | ErrorCode,
    message: str,
    data: T | None = None,
    request_id: str | None = None,
) -> ApiResponse[T]:
    """构造标准失败响应。"""
    return ApiResponse(
        code=int(code),
        message=message,
        data=data,
        request_id=request_id or request_id_ctx_var.get(),
    )
