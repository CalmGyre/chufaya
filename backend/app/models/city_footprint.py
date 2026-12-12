"""城市足迹地图点亮表 ORM 模型（city_footprints）。"""

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, Date, Index, Integer, Numeric, String
from sqlalchemy.dialects.mysql import BIGINT, INTEGER
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampSoftDeleteMixin


class CityFootprint(TimestampSoftDeleteMixin, Base):
    __tablename__ = "city_footprints"
    __table_args__ = (
        Index("idx_footprints_user_city", "user_id", "city", "deleted_at"),
        Index("idx_footprints_user_province", "user_id", "deleted_at", "province", "city"),
        Index("idx_footprints_user_coords", "user_id", "deleted_at", "lng", "lat"),
        {
            "comment": "用户城市足迹地图点亮表",
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_0900_ai_ci",
        },
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True).with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        comment="足迹点亮记录主键ID",
    )
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=False,
        comment="所属用户ID",
    )
    province: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="所属省份，如 四川省",
    )
    city: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="点亮城市，如 成都市",
    )
    adcode: Mapped[str | None] = mapped_column(
        String(16),
        nullable=True,
        default=None,
        comment="高德行政区划代码",
    )
    lng: Mapped[Decimal] = mapped_column(
        Numeric(10, 7),
        nullable=False,
        comment="城市中心/点亮经度（GCJ-02）",
    )
    lat: Mapped[Decimal] = mapped_column(
        Numeric(10, 7),
        nullable=False,
        comment="城市中心/点亮纬度（GCJ-02）",
    )
    first_visited_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        default=None,
        comment="首次到访日期",
    )
    last_visited_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        default=None,
        comment="最近到访日期",
    )
    visit_count: Mapped[int] = mapped_column(
        INTEGER(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=False,
        default=1,
        server_default="1",
        comment="累计打卡/点亮次数",
    )
    light_source: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="manual",
        server_default="manual",
        comment="点亮来源：manual/photo_wall/trip",
    )
    note: Mapped[str | None] = mapped_column(
        String(300),
        nullable=True,
        default=None,
        comment="城市足迹寄语",
    )
    cover_key: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        default=None,
        comment="城市封面图对象存储 Key",
    )
    footprint_type: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="visited",
        server_default="visited",
        comment="足迹状态：visited=已点亮, wishlist=想去心愿单",
    )
    thought_logs_json: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSON,
        nullable=True,
        default=None,
        comment="多次到访旅途感想时间轴 JSON 数组",
    )
