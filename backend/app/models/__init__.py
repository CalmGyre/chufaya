"""集中导出全部 ORM 模型，便于 Alembic 自动发现元数据。"""

from app.models.base import Base
from app.models.city_footprint import CityFootprint
from app.models.city_photo_wall import CityPhotoWall
from app.models.memory_node import MemoryNode
from app.models.photo import Photo
from app.models.travel_guide import TravelGuide
from app.models.trip import Trip
from app.models.user import User

__all__ = [
    "Base",
    "CityFootprint",
    "CityPhotoWall",
    "MemoryNode",
    "Photo",
    "TravelGuide",
    "Trip",
    "User",
]
