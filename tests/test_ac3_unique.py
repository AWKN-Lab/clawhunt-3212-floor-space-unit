"""AC3：同一会所内编号重复插入失败。

平台验收标准逐字：
3. 同一会所内编号重复插入失败（测试通过）

“会所”即 site_id。楼层与空间单元两侧都执行同一规则：同一 site 内
未删除记录的编号唯一；换会所可重号；软删除后可复用。
"""

from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from src.models import Floor, SpaceUnit
from tests.conftest import ORG_A, ORG_B, SITE_A, SITE_B, make_floor, make_space_unit


def test_same_site_same_floor_code_rejected(session):
    session.add(make_floor(site_id=SITE_A, code="F01"))
    session.commit()
    session.add(make_floor(site_id=SITE_A, code="F01"))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_same_site_same_unit_code_rejected(session, floor):
    session.add(make_space_unit(floor_id=floor.id, code="U101"))
    session.commit()
    session.add(make_space_unit(floor_id=floor.id, code="U101"))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_same_code_different_site_ok(session, floor):
    other_floor = make_floor(site_id=SITE_B, code="F01")
    session.add(other_floor)
    session.commit()

    session.add(make_space_unit(floor_id=floor.id, code="U101"))
    session.commit()
    session.add(
        make_space_unit(
            floor_id=other_floor.id, site_id=SITE_B, code="U101"
        )
    )
    session.commit()
    assert (
        session.query(SpaceUnit).filter_by(code="U101").count() == 2
    )
    assert session.query(Floor).filter_by(code="F01").count() == 2


def test_reuse_code_after_soft_delete(session, floor):
    first = make_space_unit(floor_id=floor.id, code="U201")
    session.add(first)
    session.commit()
    first.deleted_at = datetime.now(timezone.utc)
    session.commit()
    session.add(make_space_unit(floor_id=floor.id, code="U201"))
    session.commit()
    assert session.query(SpaceUnit).filter_by(code="U201").count() == 2


def test_reuse_floor_code_after_soft_delete(session):
    first = make_floor(site_id=SITE_A, code="F09")
    session.add(first)
    session.commit()
    first.deleted_at = datetime.now(timezone.utc)
    session.commit()
    session.add(make_floor(site_id=SITE_A, code="F09"))
    session.commit()
    assert session.query(Floor).filter_by(code="F09").count() == 2


def test_two_soft_deleted_same_unit_code_ok(session, floor):
    for _ in range(2):
        row = make_space_unit(floor_id=floor.id, code="U202")
        row.deleted_at = datetime.now(timezone.utc)
        session.add(row)
        session.commit()
    assert session.query(SpaceUnit).filter_by(code="U202").count() == 2


def test_same_code_different_org_same_site_rejected(session, floor):
    # 唯一范围是 site，不是 org：同一会所内换 org 也不能重号。
    session.add(make_space_unit(floor_id=floor.id, code="U301"))
    session.commit()
    session.add(
        make_space_unit(floor_id=floor.id, org_id=ORG_B, code="U301")
    )
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
