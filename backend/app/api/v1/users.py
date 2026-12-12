"""用户模块路由骨架（/api/v1/users）。"""

from fastapi import APIRouter

router = APIRouter(prefix="/users", tags=["Users"])
