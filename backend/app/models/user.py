"""用户表 ORM 模型（users）。"""

from datetime import datetime

from sqlalchemy import DateTime, Integer, SmallInteger, String, UniqueConstraint
from sqlalchemy.dialects.mysql import BIGINT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampSoftDeleteMixin


class User(TimestampSoftDeleteMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("account", name="uk_users_account"),
        {
            "comment": "用户基础信息表",
            "mysql_engine": "InnoDB",
            "mysql_charset": "utf8mb4",
            "mysql_collate": "utf8mb4_0900_ai_ci",
        },
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True).with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
        comment="用户主键ID",
    )
    account: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="登录账号（字母/数字/手机号格式）",
    )
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Argon2id 加盐密码哈希",
    )
    nickname: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="用户昵称",
    )
    avatar_key: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        default=None,
        comment="头像对象存储 Key",
    )
    status: Mapped[int] = mapped_column(
        TINYINT().with_variant(SmallInteger, "sqlite"),
        nullable=False,
        default=1,
        server_default="1",
        comment="账号状态：1=正常, 0=禁用",
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
        default=None,
        comment="最近登录时间（UTC）",
    )
