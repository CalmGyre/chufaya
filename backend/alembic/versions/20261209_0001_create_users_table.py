"""create users table

Revision ID: 20261209_0001
Revises:
Create Date: 2026-12-09 11:45:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import mysql

from alembic import op

revision: str = "20261209_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    is_mysql = op.get_context().dialect.name == "mysql"
    updated_at_default = (
        sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP")
        if is_mysql
        else sa.text("CURRENT_TIMESTAMP")
    )

    op.create_table(
        "users",
        sa.Column(
            "id",
            mysql.BIGINT(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
            comment="用户主键ID",
        ),
        sa.Column(
            "account",
            sa.String(length=64),
            nullable=False,
            comment="登录账号（字母/数字/手机号格式）",
        ),
        sa.Column(
            "password_hash",
            sa.String(length=255),
            nullable=False,
            comment="Argon2id 加盐密码哈希",
        ),
        sa.Column(
            "nickname",
            sa.String(length=50),
            nullable=False,
            comment="用户昵称",
        ),
        sa.Column(
            "avatar_key",
            sa.String(length=255),
            nullable=True,
            comment="头像对象存储 Key",
        ),
        sa.Column(
            "status",
            mysql.TINYINT().with_variant(sa.SmallInteger(), "sqlite"),
            server_default="1",
            nullable=False,
            comment="账号状态：1=正常, 0=禁用",
        ),
        sa.Column(
            "last_login_at",
            sa.DateTime(),
            nullable=True,
            comment="最近登录时间（UTC）",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
            comment="创建时间（UTC）",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=updated_at_default,
            nullable=False,
            comment="更新时间（UTC）",
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(),
            nullable=True,
            comment="软删除时间",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("account", name="uk_users_account"),
        comment="用户基础信息表",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_0900_ai_ci",
        mysql_engine="InnoDB",
    )


def downgrade() -> None:
    op.drop_table("users")
