"""旅游攻略与语音写攻略表 ORM 模型（travel_guides）。"""

from sqlalchemy import JSON, Index, Integer, String, Text
from sqlalchemy.dialects.mysql import BIGINT, INTEGER
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampSoftDeleteMixin


class TravelGuide(TimestampSoftDeleteMixin, Base):
    __tablename__ = "travel_guides"
    __table_args__ = (
        Index("idx_guides_user_list", "user_id", "deleted_at", "status", "updated_at"),
        Index("idx_guides_user_city", "user_id", "deleted_at", "city"),
        {
            "comment": "个人旅游攻略与语音攻略表",
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_0900_ai_ci",
        },
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True).with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        comment="攻略主键ID",
    )
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=False,
        comment="所属用户ID",
    )
    province: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        default=None,
        comment="目标省份",
    )
    city: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="目标城市",
    )
    title: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="攻略标题",
    )
    summary: Mapped[str | None] = mapped_column(
        String(300),
        nullable=True,
        default=None,
        comment="攻略简介摘要",
    )
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="攻略正文（Markdown）",
    )
    days: Mapped[int | None] = mapped_column(
        INTEGER(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=True,
        default=None,
        comment="行程天数",
    )
    budget: Mapped[int | None] = mapped_column(
        INTEGER(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=True,
        default=None,
        comment="人均预算（元）",
    )
    companion_type: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        default=None,
        comment="出行方式：solo/couple/friends/family/group",
    )
    tags_json: Mapped[list[str] | None] = mapped_column(
        JSON,
        nullable=True,
        default=None,
        comment="攻略标签数组",
    )
    highlights_json: Mapped[list[str] | None] = mapped_column(
        JSON,
        nullable=True,
        default=None,
        comment="攻略核心亮点列表",
    )
    cover_key: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        default=None,
        comment="封面图对象存储 Key",
    )
    source_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="manual",
        server_default="manual",
        comment="创作方式：manual=手动撰写, voice=语音生成",
    )
    voice_audio_key: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        default=None,
        comment="语音录音对象存储 Key",
    )
    voice_duration_sec: Mapped[int | None] = mapped_column(
        INTEGER(unsigned=True).with_variant(Integer, "sqlite"),
        nullable=True,
        default=None,
        comment="语音时长（秒）",
    )
    voice_transcript: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        default=None,
        comment="语音识别转写原文",
    )
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="draft",
        server_default="draft",
        comment="攻略状态：draft=草稿, published=已发布",
    )
    share_code: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        default=None,
        unique=True,
        comment="公开只读分享短码",
    )
    photo_ids_json: Mapped[list[int] | None] = mapped_column(
        JSON,
        nullable=True,
        default=None,
        comment="攻略插图关联的城市照片墙 ID 列表",
    )
