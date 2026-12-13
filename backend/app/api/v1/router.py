"""汇总 /api/v1 全部业务子路由。"""

from fastapi import APIRouter

from app.api.v1 import (
    app_update,
    auth,
    explore,
    footprints,
    geo,
    guides,
    media,
    nodes,
    photo_wall,
    photos,
    search,
    trips,
    users,
)

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(media.router)
api_router.include_router(trips.router)
api_router.include_router(nodes.router)
api_router.include_router(photos.router)
api_router.include_router(photo_wall.router)
api_router.include_router(geo.router)
api_router.include_router(footprints.router)
api_router.include_router(guides.router)
api_router.include_router(explore.router)
api_router.include_router(search.router)
api_router.include_router(app_update.router)
