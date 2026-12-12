"""照片与同步状态模块 Schema 骨架。"""

from pydantic import BaseModel


class PhotoSummary(BaseModel):
    id: int
    trip_id: int
    node_id: int
    thumb_url: str | None = None
    upload_status: str = "pending"
