"""照片管理与同步状态模块路由骨架（/api/v1/photos）。"""

from fastapi import APIRouter

router = APIRouter(prefix="/photos", tags=["Photos"])
