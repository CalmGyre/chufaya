"""全局搜索模块路由骨架（/api/v1/search）。"""

from fastapi import APIRouter

router = APIRouter(prefix="/search", tags=["Search"])
