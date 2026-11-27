# 迁移说明

`migrations/versions/0001_create_floor_space_unit.py` 是本样品唯一的迁移：

- 建 `floor` 表（会所 site_id、编号、名称、可租面积 + 业务表通用字段）
  与一条部分唯一索引 `uq_floor_site_code_alive`（同一会所内未删除
  楼层的编号唯一，软删除后可复用）。
- 建 `space_unit` 表（floor_id、编号、名称、类型、面积、工位数、朝向、
  设施 JSON、counts_for_occupancy、status + 业务表通用字段），
  `floor_id` 外键指向 `floor.id`；两条 CHECK 约束（类型 6 种、
  状态 5 种）与一条部分唯一索引 `uq_space_unit_site_code_alive`
  （同一会所内未删除空间单元的编号唯一，软删除后可复用）。

验证只在临时 SQLite 文件上跑（`ALEMBIC_SQL_URL` 指向临时文件），
不连接任何真实数据库：

```bash
export ALEMBIC_SQL_URL="sqlite:////tmp/3212-check.db"
alembic -c migrations/alembic.ini upgrade head
alembic -c migrations/alembic.ini check      # 零漂移
alembic -c migrations/alembic.ini downgrade -1
alembic -c migrations/alembic.ini upgrade head
```

一键跑全部验证见 `scripts/verify_alembic.py`，原始输出见
`evidence/alembic-20261127.log`。

落库到现有数据库（PostgreSQL）时：同一份迁移可直接用，
`postgresql_where` 已与 `sqlite_where` 写成同一条件；真实库迁移
须中标后另行授权与对接，本样品不做任何真实库操作。
