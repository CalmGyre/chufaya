"""traveler experience upgrade: wishlist, thought timeline, guide sharing & trips

Revision ID: 20261211_0003
Revises: 20261209_0002
Create Date: 2026-12-11 11:15:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import mysql

from alembic import op

revision: str = "20261211_0003"
down_revision: str | None = "20261209_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    is_mysql = op.get_context().dialect.name == "mysql"
    updated_at_default = (
        sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP")
        if is_mysql
        else sa.text("CURRENT_TIMESTAMP")
    )

    # 1. city_footprints 扩展：心愿单状态 + 多次重游感想时间轴
    op.add_column(
        "city_footprints",
        sa.Column(
            "footprint_type",
            sa.String(length=16),
            server_default="visited",
            nullable=False,
            comment="足迹状态：visited=已点亮, wishlist=想去心愿单",
        ),
    )
    op.add_column(
        "city_footprints",
        sa.Column(
            "thought_logs_json",
            sa.JSON(),
            nullable=True,
            comment="多次到访旅途感想时间轴 JSON 数组",
        ),
    )
    op.create_index(
        "idx_footprints_user_type",
        "city_footprints",
        ["user_id", "footprint_type", "deleted_at"],
    )

    # 2. travel_guides 扩展：公开只读分享码 + 关联照片墙插图
    op.add_column(
        "travel_guides",
        sa.Column(
            "share_code",
            sa.String(length=32),
            nullable=True,
            comment="公开只读分享短码",
        ),
    )
    op.add_column(
        "travel_guides",
        sa.Column(
            "photo_ids_json",
            sa.JSON(),
            nullable=True,
            comment="攻略插图关联的城市照片墙 ID 列表",
        ),
    )
    op.create_index(
        "uk_guides_share_code",
        "travel_guides",
        ["share_code"],
        unique=True,
    )

    # 3. 旅程主表 trips 与行程时间轴记忆节点表 memory_nodes
    op.create_table(
        "trips",
        sa.Column(
            "id",
            mysql.BIGINT(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
            comment="旅程主键ID",
        ),
        sa.Column(
            "user_id",
            mysql.BIGINT(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            nullable=False,
            comment="所属用户ID",
        ),
        sa.Column("title", sa.String(length=60), nullable=False, comment="旅程名称"),
        sa.Column(
            "status",
            sa.String(length=16),
            server_default="ongoing",
            nullable=False,
            comment="状态：ongoing=进行中, completed=已结束",
        ),
        sa.Column("start_date", sa.Date(), nullable=True, comment="开始日期"),
        sa.Column("end_date", sa.Date(), nullable=True, comment="结束日期"),
        sa.Column("cities_json", sa.JSON(), nullable=True, comment="目的地城市数组"),
        sa.Column(
            "cover_photo_id",
            mysql.BIGINT(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            nullable=True,
            comment="封面照片ID",
        ),
        sa.Column("cover_key", sa.String(length=255), nullable=True, comment="封面图对象存储 Key"),
        sa.Column("companion_type", sa.String(length=20), nullable=True, comment="同行标签"),
        sa.Column("description", sa.String(length=400), nullable=True, comment="旅程简介"),
        sa.Column(
            "photo_count",
            mysql.INTEGER(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            server_default="0",
            nullable=False,
            comment="照片总数",
        ),
        sa.Column(
            "node_count",
            mysql.INTEGER(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            server_default="0",
            nullable=False,
            comment="打卡节点数",
        ),
        sa.Column(
            "unlocated_photo_count",
            mysql.INTEGER(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            server_default="0",
            nullable=False,
            comment="待标注地点照片数",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=updated_at_default,
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        comment="旅程主表",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_0900_ai_ci",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_trips_user_list",
        "trips",
        ["user_id", "deleted_at", "status", "start_date", "id"],
    )
    op.create_index("idx_trips_user_year", "trips", ["user_id", "deleted_at", "start_date"])

    op.create_table(
        "memory_nodes",
        sa.Column(
            "id",
            mysql.BIGINT(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
            comment="记忆节点主键ID",
        ),
        sa.Column(
            "user_id",
            mysql.BIGINT(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            nullable=False,
            comment="所属用户ID",
        ),
        sa.Column(
            "trip_id",
            mysql.BIGINT(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            nullable=False,
            comment="所属旅程ID",
        ),
        sa.Column("happened_at", sa.DateTime(), nullable=False, comment="发生时间（UTC）"),
        sa.Column("record_date", sa.Date(), nullable=False, comment="发生自然日"),
        sa.Column("content", sa.Text(), nullable=True, comment="回忆随记文字"),
        sa.Column("mood", sa.String(length=20), nullable=True, comment="心情"),
        sa.Column("tags_json", sa.JSON(), nullable=True, comment="场景标签数组"),
        sa.Column("poi_id", sa.String(length=64), nullable=True, comment="高德 POI ID"),
        sa.Column("location_name", sa.String(length=120), nullable=True, comment="展示地点名"),
        sa.Column("province", sa.String(length=50), nullable=True, comment="所属省份"),
        sa.Column("city", sa.String(length=50), nullable=True, comment="所属城市"),
        sa.Column("district", sa.String(length=50), nullable=True, comment="所属区县"),
        sa.Column("address", sa.String(length=255), nullable=True, comment="详细地址"),
        sa.Column("lng", sa.Numeric(precision=10, scale=7), nullable=True, comment="经度（GCJ-02）"),
        sa.Column("lat", sa.Numeric(precision=10, scale=7), nullable=True, comment="纬度（GCJ-02）"),
        sa.Column(
            "has_location",
            sa.SmallInteger(),
            server_default="0",
            nullable=False,
            comment="是否有有效地点",
        ),
        sa.Column(
            "photo_count",
            mysql.INTEGER(unsigned=True).with_variant(sa.Integer(), "sqlite"),
            server_default="0",
            nullable=False,
            comment="照片数",
        ),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "source",
            sa.String(length=20),
            server_default="quick_record",
            nullable=False,
            comment="来源",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=updated_at_default,
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        comment="行程时间轴记忆节点表",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_0900_ai_ci",
        mysql_engine="InnoDB",
    )
    op.create_index(
        "idx_nodes_trip_timeline",
        "memory_nodes",
        ["trip_id", "deleted_at", "record_date", "happened_at", "sort_order"],
    )
    op.create_index(
        "idx_nodes_user_geo",
        "memory_nodes",
        ["user_id", "deleted_at", "has_location", "province", "city"],
    )
    op.create_index(
        "idx_nodes_user_coords",
        "memory_nodes",
        ["user_id", "deleted_at", "has_location", "lng", "lat"],
    )


def downgrade() -> None:
    op.drop_index("idx_nodes_user_coords", table_name="memory_nodes")
    op.drop_index("idx_nodes_user_geo", table_name="memory_nodes")
    op.drop_index("idx_nodes_trip_timeline", table_name="memory_nodes")
    op.drop_table("memory_nodes")

    op.drop_index("idx_trips_user_year", table_name="trips")
    op.drop_index("idx_trips_user_list", table_name="trips")
    op.drop_table("trips")

    op.drop_index("uk_guides_share_code", table_name="travel_guides")
    op.drop_column("travel_guides", "photo_ids_json")
    op.drop_column("travel_guides", "share_code")

    op.drop_index("idx_footprints_user_type", table_name="city_footprints")
    op.drop_column("city_footprints", "thought_logs_json")
    op.drop_column("city_footprints", "footprint_type")
