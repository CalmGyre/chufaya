"""create city_footprints, city_photo_walls, travel_guides tables

Revision ID: 20261209_0002
Revises: 20261209_0001
Create Date: 2026-12-09 14:15:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import mysql

from alembic import op

revision: str = "20261209_0002"
down_revision: str | None = "20261209_0001"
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
        "city_footprints",
        sa.Column(
            "id",
            mysql.BIGINT(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
            comment="足迹点亮记录主键ID",
        ),
        sa.Column(
            "user_id",
            mysql.BIGINT(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            nullable=False,
            comment="所属用户ID",
        ),
        sa.Column("province", sa.String(length=50), nullable=False, comment="所属省份，如 四川省"),
        sa.Column("city", sa.String(length=50), nullable=False, comment="点亮城市，如 成都市"),
        sa.Column("adcode", sa.String(length=16), nullable=True, comment="高德行政区划代码"),
        sa.Column(
            "lng",
            sa.Numeric(precision=10, scale=7),
            nullable=False,
            comment="城市中心/点亮经度（GCJ-02）",
        ),
        sa.Column(
            "lat",
            sa.Numeric(precision=10, scale=7),
            nullable=False,
            comment="城市中心/点亮纬度（GCJ-02）",
        ),
        sa.Column("first_visited_date", sa.Date(), nullable=True, comment="首次到访日期"),
        sa.Column("last_visited_date", sa.Date(), nullable=True, comment="最近到访日期"),
        sa.Column(
            "visit_count",
            mysql.INTEGER(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            server_default="1",
            nullable=False,
            comment="累计打卡/点亮次数",
        ),
        sa.Column(
            "light_source",
            sa.String(length=20),
            server_default="manual",
            nullable=False,
            comment="点亮来源：manual/photo_wall/trip",
        ),
        sa.Column("note", sa.String(length=300), nullable=True, comment="城市足迹寄语"),
        sa.Column(
            "cover_key",
            sa.String(length=255),
            nullable=True,
            comment="城市封面图对象存储 Key",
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
        sa.Column("deleted_at", sa.DateTime(), nullable=True, comment="软删除时间"),
        sa.PrimaryKeyConstraint("id"),
        comment="用户城市足迹地图点亮表",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_0900_ai_ci",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_footprints_user_city",
        "city_footprints",
        ["user_id", "city", "deleted_at"],
    )
    op.create_index(
        "idx_footprints_user_province",
        "city_footprints",
        ["user_id", "deleted_at", "province", "city"],
    )
    op.create_index(
        "idx_footprints_user_coords",
        "city_footprints",
        ["user_id", "deleted_at", "lng", "lat"],
    )

    op.create_table(
        "city_photo_walls",
        sa.Column(
            "id",
            mysql.BIGINT(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
            comment="照片墙存档主键ID",
        ),
        sa.Column(
            "user_id",
            mysql.BIGINT(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            nullable=False,
            comment="所属用户ID",
        ),
        sa.Column(
            "footprint_id",
            mysql.BIGINT(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            nullable=True,
            comment="关联城市足迹ID",
        ),
        sa.Column("province", sa.String(length=50), nullable=False, comment="所属省份"),
        sa.Column("city", sa.String(length=50), nullable=False, comment="归属城市"),
        sa.Column(
            "location_name",
            sa.String(length=120),
            nullable=True,
            comment="具体拍摄景点/地点名",
        ),
        sa.Column("title", sa.String(length=100), nullable=True, comment="照片标题"),
        sa.Column("caption", sa.String(length=500), nullable=True, comment="照片故事/备注"),
        sa.Column(
            "object_key",
            sa.String(length=255),
            nullable=False,
            comment="高清展示图对象存储 Key",
        ),
        sa.Column(
            "thumb_key",
            sa.String(length=255),
            nullable=False,
            comment="缩略图对象存储 Key",
        ),
        sa.Column(
            "width",
            mysql.INTEGER(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            nullable=True,
            comment="展示图宽度（px）",
        ),
        sa.Column(
            "height",
            mysql.INTEGER(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            nullable=True,
            comment="展示图高度（px）",
        ),
        sa.Column(
            "file_size",
            mysql.INTEGER(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            nullable=True,
            comment="展示图文件大小（Bytes）",
        ),
        sa.Column(
            "mime_type",
            sa.String(length=32),
            server_default="image/jpeg",
            nullable=False,
            comment="图片 MIME 类型",
        ),
        sa.Column("taken_at", sa.DateTime(), nullable=True, comment="拍摄时间（UTC）"),
        sa.Column(
            "lng",
            sa.Numeric(precision=10, scale=7),
            nullable=True,
            comment="拍摄经度（GCJ-02）",
        ),
        sa.Column(
            "lat",
            sa.Numeric(precision=10, scale=7),
            nullable=True,
            comment="拍摄纬度（GCJ-02）",
        ),
        sa.Column("tags_json", sa.JSON(), nullable=True, comment="照片标签数组"),
        sa.Column(
            "is_city_cover",
            mysql.TINYINT().with_variant(sa.SmallInteger(), "sqlite"),
            server_default="0",
            nullable=False,
            comment="是否为城市照片墙封面：1=是, 0=否",
        ),
        sa.Column(
            "sort_order",
            sa.Integer(),
            server_default="0",
            nullable=False,
            comment="展示排序权重",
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
        sa.Column("deleted_at", sa.DateTime(), nullable=True, comment="软删除时间"),
        sa.PrimaryKeyConstraint("id"),
        comment="城市旅行照片墙存档表",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_0900_ai_ci",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_photowall_user_city",
        "city_photo_walls",
        ["user_id", "deleted_at", "city", "taken_at"],
    )
    op.create_index(
        "idx_photowall_user_province",
        "city_photo_walls",
        ["user_id", "deleted_at", "province", "city"],
    )
    op.create_index("idx_photowall_footprint", "city_photo_walls", ["footprint_id", "deleted_at"])

    op.create_table(
        "travel_guides",
        sa.Column(
            "id",
            mysql.BIGINT(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
            comment="攻略主键ID",
        ),
        sa.Column(
            "user_id",
            mysql.BIGINT(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            nullable=False,
            comment="所属用户ID",
        ),
        sa.Column("province", sa.String(length=50), nullable=True, comment="目标省份"),
        sa.Column("city", sa.String(length=50), nullable=False, comment="目标城市"),
        sa.Column("title", sa.String(length=100), nullable=False, comment="攻略标题"),
        sa.Column("summary", sa.String(length=300), nullable=True, comment="攻略简介摘要"),
        sa.Column("content", sa.Text(), nullable=False, comment="攻略正文（Markdown）"),
        sa.Column(
            "days",
            mysql.INTEGER(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            nullable=True,
            comment="行程天数",
        ),
        sa.Column(
            "budget",
            mysql.INTEGER(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            nullable=True,
            comment="人均预算（元）",
        ),
        sa.Column(
            "companion_type",
            sa.String(length=20),
            nullable=True,
            comment="出行方式：solo/couple/friends/family/group",
        ),
        sa.Column("tags_json", sa.JSON(), nullable=True, comment="攻略标签数组"),
        sa.Column("highlights_json", sa.JSON(), nullable=True, comment="攻略核心亮点列表"),
        sa.Column(
            "cover_key",
            sa.String(length=255),
            nullable=True,
            comment="封面图对象存储 Key",
        ),
        sa.Column(
            "source_type",
            sa.String(length=20),
            server_default="manual",
            nullable=False,
            comment="创作方式：manual=手动撰写, voice=语音生成",
        ),
        sa.Column(
            "voice_audio_key",
            sa.String(length=255),
            nullable=True,
            comment="语音录音对象存储 Key",
        ),
        sa.Column(
            "voice_duration_sec",
            mysql.INTEGER(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            nullable=True,
            comment="语音时长（秒）",
        ),
        sa.Column("voice_transcript", sa.Text(), nullable=True, comment="语音识别转写原文"),
        sa.Column(
            "status",
            sa.String(length=16),
            server_default="draft",
            nullable=False,
            comment="攻略状态：draft=草稿, published=已发布",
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
        sa.Column("deleted_at", sa.DateTime(), nullable=True, comment="软删除时间"),
        sa.PrimaryKeyConstraint("id"),
        comment="个人旅游攻略与语音攻略表",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_0900_ai_ci",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_guides_user_list",
        "travel_guides",
        ["user_id", "deleted_at", "status", "updated_at"],
    )
    op.create_index("idx_guides_user_city", "travel_guides", ["user_id", "deleted_at", "city"])


def downgrade() -> None:
    op.drop_index("idx_guides_user_city", table_name="travel_guides")
    op.drop_index("idx_guides_user_list", table_name="travel_guides")
    op.drop_table("travel_guides")

    op.drop_index("idx_photowall_footprint", table_name="city_photo_walls")
    op.drop_index("idx_photowall_user_province", table_name="city_photo_walls")
    op.drop_index("idx_photowall_user_city", table_name="city_photo_walls")
    op.drop_table("city_photo_walls")

    op.drop_index("idx_footprints_user_coords", table_name="city_footprints")
    op.drop_index("idx_footprints_user_province", table_name="city_footprints")
    op.drop_index("idx_footprints_user_city", table_name="city_footprints")
    op.drop_table("city_footprints")
