"""旅程表 ORM 模型（trips）。"""

from datetime import date
from typing import Any

from sqlalchemy import JSON, Date, Index, Integer, String
from sqlalchemy.dialects.mysql import BIGINT, INTEGER
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampSoftDeleteMixin


class Trip(TimestampSoftDeleteMixin, Base):
    __tablename__ = "trips"
    __table_args__ = (
        Index("idx_trips_user_list", "user_id", "deleted_at", "status", "start_date", "id"),
        Index("idx_trips_user_year", "user_id", "deleted_at", "start_date"),
        {
            "comment": "旅程主表",
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_0900_ai_ci",
        },
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True).with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        comment="旅程主键ID",
    )
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=False,
        comment="所属用户ID",
    )
    title: Mapped[str] = mapped_column(
        String(60),
        nullable=False,
        comment="旅程名称（业务上限30字）",
    )
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="ongoing",
        server_default="ongoing",
        comment="状态：ongoing=进行中, completed=已结束",
    )
    start_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        default=None,
        comment="开始日期",
    )
    end_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        default=None,
        comment="结束日期",
    )
    cities_json: Mapped[list[str] | None] = mapped_column(
        JSON,
        nullable=True,
        default=None,
        comment="目的地城市数组",
    )
    cover_photo_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=True,
        default=None,
        comment="封面照片ID",
    )
    cover_key: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        default=None,
        comment="封面图对象存储 Key",
    )
    companion_type: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        default=None,
        comment="同行标签：solo/couple/friends/family/group",
    )
    description: Mapped[str | None] = mapped_column(
        String(400),
        nullable=True,
        default=None,
        comment="旅程简介（业务上限200字）",
    )
    photo_count: Mapped[int] = mapped_column(
        INTEGER(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=False,
        default=0,
        server_default="0",
        comment="冗余统计：照片总数",
    )
    node_count: Mapped[int] = mapped_column(
        INTEGER(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=False,
        default=0,
        server_default="0",
        comment="冗余统计：已定位打卡地点数",
    )
    unlocated_photo_count: Mapped[int] = mapped_column(
        INTEGER(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=False,
        default=0,
        server_default="0",
        comment="冗余统计：待标注地点照片数",
    )

    def __repr__(self) -> str:
        return f"<Trip id={self.id} title={self.title!r}>"

    def to_summary_dict(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "status": self.status}
