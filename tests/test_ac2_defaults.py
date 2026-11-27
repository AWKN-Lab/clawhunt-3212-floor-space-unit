"""AC2：共享空间类型默认 counts_for_occupancy 为 false。

平台验收标准逐字：
2. 会议室、洽谈室、多功能厅、录音间默认 counts_for_occupancy 为 false（测试断言）

对照：独立办公室与开放工位区默认计入出租率（true）；显式传入的值
不受默认值干扰。
"""

import pytest

from src.models import SHARED_TYPES, SpaceUnit
from tests.conftest import make_space_unit


@pytest.mark.parametrize(
    "unit_type",
    ["meeting_room", "talk_room", "multi_hall", "studio"],
)
def test_shared_types_default_not_counted(session, floor, unit_type):
    row = make_space_unit(
        floor_id=floor.id, code=f"U-{unit_type}", type=unit_type
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    assert row.counts_for_occupancy is False


@pytest.mark.parametrize("unit_type", ["private_office", "open_area"])
def test_non_shared_types_default_counted(session, floor, unit_type):
    row = make_space_unit(
        floor_id=floor.id, code=f"U-{unit_type}", type=unit_type
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    assert row.counts_for_occupancy is True


def test_shared_types_cover_all_four(session, floor):
    assert set(SHARED_TYPES) == {
        "meeting_room",
        "talk_room",
        "multi_hall",
        "studio",
    }
    for unit_type in SHARED_TYPES:
        row = make_space_unit(
            floor_id=floor.id, code=f"U-all-{unit_type}", type=unit_type
        )
        session.add(row)
    session.commit()
    rows = session.query(SpaceUnit).filter_by(site_id=floor.site_id).all()
    assert len(rows) == 4
    assert all(r.counts_for_occupancy is False for r in rows)


def test_explicit_value_overrides_default(session, floor):
    forced = make_space_unit(
        floor_id=floor.id,
        code="U-force-true",
        type="meeting_room",
        counts_for_occupancy=True,
    )
    session.add(forced)
    session.commit()
    session.refresh(forced)
    assert forced.counts_for_occupancy is True

    forced_off = make_space_unit(
        floor_id=floor.id,
        code="U-force-false",
        type="private_office",
        counts_for_occupancy=False,
    )
    session.add(forced_off)
    session.commit()
    session.refresh(forced_off)
    assert forced_off.counts_for_occupancy is False
