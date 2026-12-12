"""记忆节点与随手记模块路由骨架（/api/v1/nodes）。"""

from fastapi import APIRouter

router = APIRouter(prefix="/nodes", tags=["Nodes"])
