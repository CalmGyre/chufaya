"""照片元数据表 ORM 模型（photos）。"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Index, Integer, Numeric, SmallInteger, String
from sqlalchemy.dialects.mysql import BIGINT, INTEGER
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampSoftDeleteMixin


class Photo(TimestampSoftDeleteMixin, Base):
    __tablename__ = "photos"
    __table_args__ = (
        Index("idx_photos_node_sort", "node_id", "deleted_at", "sort_order", "id"),
        Index("idx_photos_trip_unlocated", "trip_id", "deleted_at", "has_location", "taken_at"),
        Index("idx_photos_user_sync", "user_id", "deleted_at", "upload_status"),
        Index("idx_photos_trip_client", "trip_id", "client_asset_id", "deleted_at"),
        {"comment": "照片元数据与同步状态表", "mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True,
        comment="照片主键ID",
    )
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        nullable=False,
        comment="所属用户ID",
    )
    trip_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        nullable=False,
        comment="所属旅程ID",
    )
    node_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        nullable=False,
        comment="所属记忆节点ID",
    )
    client_asset_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        default=None,
        comment="端侧相册资源唯一标识/摘要",
    )
    object_key: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="高清展示图对象存储 Key",
    )
    thumb_key: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="缩略图对象存储 Key",
    )
    width: Mapped[int | None] = mapped_column(
        INTEGER(unsigned=True),
        nullable=True,
        default=None,
        comment="展示图宽度（px）",
    )
    height: Mapped[int | None] = mapped_column(
        INTEGER(unsigned=True),
        nullable=True,
        default=None,
        comment="展示图高度（px）",
    )
    file_size: Mapped[int | None] = mapped_column(
        INTEGER(unsigned=True),
        nullable=True,
        default=None,
        comment="展示图文件大小（Bytes）",
    )
    mime_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="image/jpeg",
        server_default="image/jpeg",
        comment="图片 MIME 类型",
    )
    taken_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
        default=None,
        comment="原始拍摄时间（UTC）",
    )
    caption: Mapped[str | None] = mapped_column(
        String(300),
        nullable=True,
        default=None,
        comment="单张照片备注文字",
    )
    lng: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 7),
        nullable=True,
        default=None,
        comment="照片经度（GCJ-02）",
    )
    lat: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 7),
        nullable=True,
        default=None,
        comment="照片纬度（GCJ-02）",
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
    location_name: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
        default=None,
        comment="照片拍摄地点名",
    )
    has_location: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        default=0,
        server_default="0",
        comment="是否有有效地点：1=是, 0=否",
    )
    upload_status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="pending",
        server_default="pending",
        comment="云端同步状态：pending/synced/failed",
    )
    sort_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
        comment="节点内展示顺序",
    )
