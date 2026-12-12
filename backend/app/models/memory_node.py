"""行程记忆节点表 ORM 模型（memory_nodes）。"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, Date, DateTime, Index, Integer, Numeric, SmallInteger, String, Text
from sqlalchemy.dialects.mysql import BIGINT, INTEGER
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampSoftDeleteMixin


class MemoryNode(TimestampSoftDeleteMixin, Base):
    __tablename__ = "memory_nodes"
    __table_args__ = (
        Index(
            "idx_nodes_trip_timeline",
            "trip_id",
            "deleted_at",
            "record_date",
            "happened_at",
            "sort_order",
        ),
        Index(
            "idx_nodes_user_geo",
            "user_id",
            "deleted_at",
            "has_location",
            "province",
            "city",
        ),
        Index(
            "idx_nodes_user_coords",
            "user_id",
            "deleted_at",
            "has_location",
            "lng",
            "lat",
        ),
        {
            "comment": "行程时间轴记忆节点表",
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_0900_ai_ci",
        },
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True).with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        comment="记忆节点主键ID",
    )
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=False,
        comment="所属用户ID（冗余用于权限隔离与全局足迹查询）",
    )
    trip_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=False,
        comment="所属旅程ID",
    )
    happened_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        comment="发生/拍摄时间（UTC）",
    )
    record_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="发生自然日（北京时间 YYYY-MM-DD）",
    )
    content: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        default=None,
        comment="回忆随记文字（业务上限500字）",
    )
    mood: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        default=None,
        comment="心情枚举：happy/amazed/relaxed/foodie/tired/moved",
    )
    tags_json: Mapped[list[str] | None] = mapped_column(
        JSON,
        nullable=True,
        default=None,
        comment="场景标签数组",
    )
    poi_id: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        default=None,
        comment="高德 POI ID",
    )
    location_name: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
        default=None,
        comment="展示地点/POI名称",
    )
    province: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        default=None,
        comment="所属省份",
    )
    city: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        default=None,
        comment="所属城市",
    )
    district: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        default=None,
        comment="所属区县",
    )
    address: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        default=None,
        comment="详细地址",
    )
    lng: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 7),
        nullable=True,
        default=None,
        comment="经度（GCJ-02）",
    )
    lat: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 7),
        nullable=True,
        default=None,
        comment="纬度（GCJ-02）",
    )
    has_location: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        default=0,
        server_default="0",
        comment="是否已标注有效地点：1=是, 0=否",
    )
    photo_count: Mapped[int] = mapped_column(
        INTEGER(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=False,
        default=0,
        server_default="0",
        comment="冗余统计：节点下照片数",
    )
    sort_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
        comment="同时间排序权重",
    )
    source: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="quick_record",
        server_default="quick_record",
        comment="来源：quick_record/batch_import/manual",
    )
