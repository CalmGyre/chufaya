"""记忆节点与时间轴模块 Schema 骨架。"""

from datetime import date, datetime

from pydantic import BaseModel


class MemoryNodeSummary(BaseModel):
    id: int
    trip_id: int
    record_date: date
    happened_at: datetime
    location_name: str | None = None
