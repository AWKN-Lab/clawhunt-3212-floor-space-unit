"""pytest 配置：仓根进 sys.path；Alembic 与临时 SQLite 夹具。

每个测试用全新的临时 SQLite 文件：先 ``alembic upgrade head`` 建库，
再用 SQLAlchemy 会话操作；结束时关闭连接并删除文件。
外键用 PRAGMA foreign_keys=ON 打开（SQLite 默认不强制外键），
否则 space_unit.floor_id 的外键测不到。
"""

from __future__ import annotations

import os
import subprocess
import sys
import uuid

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.models import Floor, SpaceUnit  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALEMBIC_INI = os.path.join(ROOT, "migrations", "alembic.ini")

# 虚构数据：固定 UUID 与编号，不含任何真实客户信息。
ORG_A = uuid.UUID("11111111-1111-4111-8111-111111111111")
ORG_B = uuid.UUID("22222222-2222-4222-8222-222222222222")
SITE_A = uuid.UUID("33333333-3333-4333-8333-333333333333")
SITE_B = uuid.UUID("44444444-4444-4444-8444-444444444444")


def run_alembic(*args: str, db_path: str) -> subprocess.CompletedProcess:
    """在仓根跑 alembic CLI，数据库指向临时 SQLite 文件。返回 CompletedProcess。"""
    env = dict(os.environ, ALEMBIC_SQL_URL=f"sqlite:///{db_path}")
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", ALEMBIC_INI, *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )


def make_floor(
    org_id: uuid.UUID = ORG_A,
    site_id: uuid.UUID = SITE_A,
    code: str = "F01",
    name: str = "虚构一层",
    rentable_area: float = 1000,
) -> Floor:
    """一层虚构楼层。编号、名称、面积均为虚构值。"""
    return Floor(
        org_id=org_id,
        site_id=site_id,
        code=code,
        name=name,
        rentable_area=rentable_area,
    )


def make_space_unit(
    floor_id: uuid.UUID,
    org_id: uuid.UUID = ORG_A,
    site_id: uuid.UUID = SITE_A,
    code: str = "U101",
    name: str = "虚构单元",
    type: str = "private_office",
    area: float = 50,
    seats: int | None = 4,
    orientation: str | None = "南",
    facilities: dict | None = None,
    status: str = "available",
    **kwargs,
) -> SpaceUnit:
    """一个虚构空间单元。counts_for_occupancy 不传时走模型默认值。"""
    return SpaceUnit(
        org_id=org_id,
        site_id=site_id,
        floor_id=floor_id,
        code=code,
        name=name,
        type=type,
        area=area,
        seats=seats,
        orientation=orientation,
        facilities=facilities if facilities is not None else {"projector": True},
        status=status,
        **kwargs,
    )


@pytest.fixture()
def db_path(tmp_path):
    """全新临时 SQLite 文件路径（文件本身由 alembic 创建）。"""
    return str(tmp_path / "test-3212.db")


@pytest.fixture()
def upgraded_db(db_path):
    """upgrade head 后的数据库路径。"""
    proc = run_alembic("upgrade", "head", db_path=db_path)
    assert proc.returncode == 0, f"alembic upgrade head 失败：\n{proc.stdout}\n{proc.stderr}"
    yield db_path
    run_alembic("downgrade", "base", db_path=db_path)


@pytest.fixture()
def session(upgraded_db):
    """带外键强制的 SQLAlchemy 会话。"""
    engine = create_engine(f"sqlite:///{upgraded_db}")

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    sess = Session(engine)
    yield sess
    sess.close()
    engine.dispose()


@pytest.fixture()
def floor(session):
    """SITE_A 下已入库的一层虚构楼层（编号 F01）。"""
    row = make_floor()
    session.add(row)
    session.commit()
    return row
