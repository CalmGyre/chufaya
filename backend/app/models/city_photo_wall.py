"""城市旅行照片墙存档表 ORM 模型（city_photo_walls）。"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import JSON, DateTime, Index, Integer, Numeric, SmallInteger, String
from sqlalchemy.dialects.mysql import BIGINT, INTEGER, TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampSoftDeleteMixin


class CityPhotoWall(TimestampSoftDeleteMixin, Base):
    __tablename__ = "city_photo_walls"
    __table_args__ = (
        Index("idx_photowall_user_city", "user_id", "deleted_at", "city", "taken_at"),
        Index("idx_photowall_user_province", "user_id", "deleted_at", "province", "city"),
        Index("idx_photowall_footprint", "footprint_id", "deleted_at"),
        {
            "comment": "城市旅行照片墙存档表",
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_0900_ai_ci",
        },
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True).with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        comment="照片墙存档主键ID",
    )
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=False,
        comment="所属用户ID",
    )
    footprint_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=True,
        default=None,
        comment="关联城市足迹ID",
    )
    province: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="所属省份",
    )
    city: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="归属城市",
    )
    location_name: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
        default=None,
        comment="具体拍摄景点/地点名",
    )
    title: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        default=None,
        comment="照片标题",
    )
    caption: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
        default=None,
        comment="照片故事/备注",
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
        INTEGER(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=True,
        default=None,
        comment="展示图宽度（px）",
    )
    height: Mapped[int | None] = mapped_column(
        INTEGER(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=True,
        default=None,
        comment="展示图高度（px）",
    )
    file_size: Mapped[int | None] = mapped_column(
        INTEGER(unsigned=True).with_variant(Integer, "sqlite"),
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
        comment="拍摄时间（UTC）",
    )
    lng: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 7),
        nullable=True,
        default=None,
        comment="拍摄经度（GCJ-02）",
    )
    lat: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 7),
        nullable=True,
        default=None,
        comment="拍摄纬度（GCJ-02）",
    )
    tags_json: Mapped[list[str] | None] = mapped_column(
        JSON,
        nullable=True,
        default=None,
        comment="照片标签数组",
    )
    is_city_cover: Mapped[int] = mapped_column(
        TINYINT().with_variant(SmallInteger, "sqlite"),
        nullable=False,
        default=0,
        server_default="0",
        comment="是否为城市照片墙封面：1=是, 0=否",
    )
    sort_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
        comment="展示排序权重",
    )
