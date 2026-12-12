"""统一业务错误码与自定义业务异常定义（严格对齐 docs/API.md）。"""

from enum import IntEnum
from typing import Any


class ErrorCode(IntEnum):
    """全局分段错误码规范。"""

    # 成功
    OK = 0

    # 通用参数与权限 1xxxx
    VALIDATION_ERROR = 10001
    NOT_FOUND = 10002
    FORBIDDEN = 10003
    RATE_LIMITED = 10004
    CONFLICT = 10005

    # 账号鉴权 2xxxx
    UNAUTHORIZED = 20001
    ACCESS_TOKEN_EXPIRED = 20002
    REFRESH_TOKEN_INVALID = 20003
    INVALID_CREDENTIALS = 20004
    LOGIN_LOCKED = 20005
    ACCOUNT_ALREADY_EXISTS = 20006
    ACCOUNT_DISABLED = 20007

    # 旅程模块 3xxxx
    TRIP_NOT_FOUND = 30001
    INVALID_TRIP_DATE_RANGE = 30002

    # 节点、照片与足迹 4xxxx
    NODE_NOT_FOUND = 40001
    INVALID_NODE_MERGE = 40002
    PHOTO_NOT_FOUND = 40003
    PHOTO_LIMIT_EXCEEDED = 40004
    UNSUPPORTED_MEDIA_TYPE = 40005
    FOOTPRINT_NOT_FOUND = 40006
    PHOTO_WALL_ITEM_NOT_FOUND = 40007

    # 地理与对象存储 5xxxx
    GEO_SERVICE_UNAVAILABLE = 50001
    INVALID_COORDINATES = 50002
    STORAGE_PRESIGN_FAILED = 50003

    # 攻略与语音模块 6xxxx
    GUIDE_NOT_FOUND = 60001
    VOICE_TRANSCRIPTION_FAILED = 60002

    # 城市探索与天气推荐 7xxxx
    EXPLORE_CITY_NOT_FOUND = 70001
    WEATHER_SERVICE_UNAVAILABLE = 70002

    # 服务端内部异常 9xxxx
    INTERNAL_ERROR = 90001


class AppException(Exception):
    """统一业务异常基类，由全局异常处理器捕获并包装为 ApiResponse。"""

    def __init__(
        self,
        code: ErrorCode = ErrorCode.INTERNAL_ERROR,
        message: str = "请求处理失败",
        http_status: int = 400,
        data: Any = None,
    ) -> None:
        self.code = int(code)
        self.message = message
        self.http_status = http_status
        self.data = data
        super().__init__(message)
