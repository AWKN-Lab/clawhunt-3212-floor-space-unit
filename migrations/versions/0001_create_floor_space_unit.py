"""create floor + space_unit

Revision ID: 0001
Revises:
Create Date: 2026-11-27

任务编码：S2-SPACE-001。对应平台验收标准（#3212，逐字）：
1. alembic upgrade head 与 downgrade -1 均成功
2. 会议室、洽谈室、多功能厅、录音间默认 counts_for_occupancy 为 false（测试断言）
3. 同一会所内编号重复插入失败（测试通过）

DDL 与 src/models.py 的定义逐字一致，alembic check 用模型 metadata
做真比对。部分唯一索引在 SQLite 与 PostgreSQL 用同一 WHERE 条件。

counts_for_occupancy 的按类型分流默认值在模型层（SQLAlchemy column
default，见 src/models.py）；DDL 层只给常量 server_default=false
兜底，因为 SQLite 拒绝非常量列默认值（实测报错 "default value of
column [counts_for_occupancy] is not constant"）。
"""

from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "floor",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("rentable_area", sa.Numeric(10, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    # AC3（楼层侧）：部分唯一索引。同一会所内未删除楼层的编号唯一；
    # 软删除（deleted_at 非空）后可复用。
    op.create_index(
        "uq_floor_site_code_alive",
        "floor",
        ["site_id", "code"],
        unique=True,
        sqlite_where=sa.text("deleted_at IS NULL"),
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "space_unit",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("floor_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("area", sa.Numeric(10, 2), nullable=False),
        sa.Column("seats", sa.Integer(), nullable=True),
        sa.Column("orientation", sa.String(length=32), nullable=True),
        sa.Column("facilities", sa.JSON(), nullable=True),
        sa.Column(
            "counts_for_occupancy",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "type IN ('private_office', 'open_area', 'meeting_room', "
            "'talk_room', 'multi_hall', 'studio')",
            name="ck_space_unit_type_values",
        ),
        sa.CheckConstraint(
            "status IN ('available', 'reserved', 'leased', 'maintenance', "
            "'disabled')",
            name="ck_space_unit_status_values",
        ),
        sa.ForeignKeyConstraint(["floor_id"], ["floor.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    # AC3（空间单元侧）：部分唯一索引。同一会所内未删除空间单元的编号唯一；
    # 软删除（deleted_at 非空）后可复用。
    op.create_index(
        "uq_space_unit_site_code_alive",
        "space_unit",
        ["site_id", "code"],
        unique=True,
        sqlite_where=sa.text("deleted_at IS NULL"),
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    # downgrade 是 upgrade 的精确逆操作：两张表都是本次迁移创建的。
    op.drop_index("uq_space_unit_site_code_alive", table_name="space_unit")
    op.drop_table("space_unit")
    op.drop_index("uq_floor_site_code_alive", table_name="floor")
    op.drop_table("floor")
