"""SQLAlchemy 模型：#3212 楼层与空间单元模型及迁移。

任务编码：S2-SPACE-001。平台验收标准逐字见各测试文件头。

表：
- ``floor``：楼层表。site_id、编号（code）、名称、可租面积
  （rentable_area，平方米，Numeric(10, 2)）；业务表通用字段
  id（UUID）、org_id、site_id、created_at、created_by、updated_at、
  deleted_at（软删除）。
- ``space_unit``：空间单元表。floor_id、编号（code）、名称、类型
  （type：private_office 独立办公室 / open_area 开放工位区 /
  meeting_room 会议室 / talk_room 洽谈室 / multi_hall 多功能厅 /
  studio 录音间）、面积（area，平方米，Numeric(10, 2)）、工位数
  （seats）、朝向（orientation）、设施（facilities，JSON）、
  counts_for_occupancy 是否计入出租率、status（available /
  reserved / leased / maintenance / disabled）；业务表通用字段同上。

约束（与 migrations/versions/0001_create_floor_space_unit.py 的 DDL
逐字一致，``alembic check`` 用这份 metadata 做零漂移比对）：
- ``uq_floor_site_code_alive``：部分唯一索引
  ``(site_id, code) WHERE deleted_at IS NULL`` —— 同一会所内两条
  未删除楼层不得用相同编号；软删除后可复用。
- ``uq_space_unit_site_code_alive``：部分唯一索引
  ``(site_id, code) WHERE deleted_at IS NULL`` —— 同一会所内两条
  未删除空间单元不得用相同编号；软删除后可复用。
- ``ck_space_unit_type_values``：``type`` 只能是上述 6 种。
- ``ck_space_unit_status_values``：``status`` 只能是上述 5 种。
- ``space_unit.floor_id`` 外键指向 ``floor.id``。

counts_for_occupancy 默认值（AC2）：
- 共享空间类型（meeting_room / talk_room / multi_hall / studio）
  默认 false；private_office / open_area 默认 true。
- 分流逻辑在应用层：SQLAlchemy column default
  （``_occupancy_default``，按插入行的 type 计算）。
  原因：SQLite 列默认值只接受常量，CASE 表达式写不进 DDL
  （实测报错 "default value of column [counts_for_occupancy]
  is not constant"）；DDL 层另给常量 server_default=false 兜底
  （共享空间方向安全）。PostgreSQL 生产迁移可把 server_default
  改为 CASE 表达式，见 README 表结构说明。

测试数据全部虚构，不出现任何真实客户名称与真实个人信息。
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    MetaData,
    Numeric,
    String,
    Uuid,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

#: 共享空间类型：默认不计入出租率（AC2）。
SHARED_TYPES = ("meeting_room", "talk_room", "multi_hall", "studio")

#: 全部空间单元类型（AC2 逐字顺序与任务描述一致）。
SPACE_UNIT_TYPES = (
    "private_office",
    "open_area",
    "meeting_room",
    "talk_room",
    "multi_hall",
    "studio",
)

#: 全部空间单元状态（任务描述逐字）。
SPACE_UNIT_STATUSES = (
    "available",
    "reserved",
    "leased",
    "maintenance",
    "disabled",
)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _occupancy_default(context) -> bool:
    """按 type 计算 counts_for_occupancy 默认值：共享空间类型为 False。"""
    params = context.get_current_parameters()
    return params.get("type") not in SHARED_TYPES


class Floor(Base):
    """楼层表。"""

    __tablename__ = "floor"
    __table_args__ = (
        Index(
            "uq_floor_site_code_alive",
            "site_id",
            "code",
            unique=True,
            sqlite_where=text("deleted_at IS NULL"),
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    rentable_area: Mapped[float] = mapped_column(
        Numeric(10, 2), nullable=False, default=0
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now
    )
    created_by: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now, onupdate=_now
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class SpaceUnit(Base):
    """空间单元表。"""

    __tablename__ = "space_unit"
    __table_args__ = (
        CheckConstraint(
            "type IN ('private_office', 'open_area', 'meeting_room', "
            "'talk_room', 'multi_hall', 'studio')",
            name="ck_space_unit_type_values",
        ),
        CheckConstraint(
            "status IN ('available', 'reserved', 'leased', 'maintenance', "
            "'disabled')",
            name="ck_space_unit_status_values",
        ),
        Index(
            "uq_space_unit_site_code_alive",
            "site_id",
            "code",
            unique=True,
            sqlite_where=text("deleted_at IS NULL"),
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    floor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("floor.id"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    area: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False, default=0)
    seats: Mapped[int | None] = mapped_column(Integer, nullable=True)
    orientation: Mapped[str | None] = mapped_column(String(32), nullable=True)
    facilities: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    counts_for_occupancy: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=_occupancy_default,
        server_default=sa.false(),
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="available")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now
    )
    created_by: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now, onupdate=_now
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
