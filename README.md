# ClawHunt #3212 最小样品：楼层与空间单元模型及迁移

任务编码：**S2-SPACE-001**。ClawHunt 工单 #3212
（会员空间平台 · 楼层与空间单元模型及迁移），
Stage ii 数据与权限底座 · 模块：空间与租约。

本仓库是投标用的**最小可验证样品**：建 `floor` 与 `space_unit`
两张表的 SQLAlchemy 模型 + 一条 Alembic 迁移 + 覆盖三条验收标准
的单元测试。全部用虚构测试数据，不出现任何真实客户名称与真实
个人信息；不连接任何真实数据库，验证只在临时 SQLite 文件上跑。

## 一键复跑

```bash
bash setup.sh
```

setup.sh 依次做三件事，任何一步失败都退出非零：

1. `scripts/verify_alembic.py`——临时 SQLite 上
`upgrade head / check / downgrade -1 / upgrade head`；
2. `pytest -q`——全量单元测试；
3. `sha256sum -c MANIFEST`——核对仓内文件清单。

实测结果（2026-11-27，Python 3.12.3，见 `evidence/` 原始日志）：

- Alembic 验证：PASS（upgrade head 成功、alembic check 零漂移、
downgrade -1 成功、二次 upgrade head 成功）。
- pytest：18 passed。
- 变异自证：PASS（删唯一索引后 AC3 测试变红，见下）。
- MANIFEST：全部文件 SHA256 核对通过。

## 表结构说明

### floor（楼层）

| 列 | 类型 | 说明 |
|---|---|---|
| id | UUID（PK） | 主键 |
| org_id | UUID，非空 | 组织 |
| site_id | UUID，非空 | 会所 |
| code | String(32)，非空 | 楼层编号，同一会所内唯一（见下） |
| name | String(128)，非空 | 楼层名称 |
| rentable_area | Numeric(10, 2)，非空 | 可租面积（平方米） |
| created_at / created_by / updated_at / deleted_at | — | 业务表通用字段（软删除） |

部分唯一索引 `uq_floor_site_code_alive`：
`(site_id, code) WHERE deleted_at IS NULL`——同一会所内两条
未删除楼层不得用相同编号；软删除后可复用。

### space_unit（空间单元）

| 列 | 类型 | 说明 |
|---|---|---|
| id | UUID（PK） | 主键 |
| org_id | UUID，非空 | 组织 |
| site_id | UUID，非空 | 会所 |
| floor_id | UUID，非空，FK → floor.id | 所属楼层 |
| code | String(32)，非空 | 单元编号，同一会所内唯一（见下） |
| name | String(128)，非空 | 单元名称 |
| type | String(32)，非空 | 见类型表 |
| area | Numeric(10, 2)，非空 | 面积（平方米） |
| seats | Integer，可空 | 工位数 |
| orientation | String(32)，可空 | 朝向 |
| facilities | JSON，可空 | 设施 |
| counts_for_occupancy | Boolean，非空 | 是否计入出租率，默认值见下 |
| status | String(32)，非空，默认 available | 见状态表 |
| created_at / created_by / updated_at / deleted_at | — | 业务表通用字段（软删除） |

类型（`type`，CHECK 约束 `ck_space_unit_type_values`）：

| 值 | 含义 | 默认计入出租率 |
|---|---|---|
| private_office | 独立办公室 | 是（true） |
| open_area | 开放工位区 | 是（true） |
| meeting_room | 会议室 | 否（false） |
| talk_room | 洽谈室 | 否（false） |
| multi_hall | 多功能厅 | 否（false） |
| studio | 录音间 | 否（false） |

状态（`status`，CHECK 约束 `ck_space_unit_status_values`）：
available / reserved / leased / maintenance / disabled。

部分唯一索引 `uq_space_unit_site_code_alive`：
`(site_id, code) WHERE deleted_at IS NULL`——同一会所内两条
未删除空间单元不得用相同编号；软删除后可复用。

### counts_for_occupancy 默认值（AC2 的实现说明）

共享空间类型（会议室、洽谈室、多功能厅、录音间）默认 false，
其余类型默认 true。分流逻辑在应用层：SQLAlchemy column default
（`src/models.py` 的 `_occupancy_default`，按插入行的 type 计算），
DDL 层另给常量 `server_default=false` 兜底（共享空间方向安全）。

为什么不用 CASE 表达式写进 DDL：SQLite 列默认值只接受常量，
实测 `CASE WHEN type IN (...) THEN false ELSE true END` 写进迁移
会报 `sqlite3.OperationalError: default value of column
[counts_for_occupancy] is not constant`，upgrade 直接失败。
PostgreSQL 生产迁移可把 server_default 改为 CASE 表达式，
落库时由核心团队确认；本样品的测试断言（ORM 插入后读值）
覆盖四种共享类型与两种非共享类型，见
`tests/test_ac2_defaults.py`。

## 验收标准与证据

平台验收标准逐字（#3212）：

1. `alembic upgrade head 与 downgrade -1 均成功`
2. `会议室、洽谈室、多功能厅、录音间默认 counts_for_occupancy 为 false（测试断言）`
3. `同一会所内编号重复插入失败（测试通过）`

逐条证据在 `ACCEPTANCE-EVIDENCE.md`（含真实命令输出逐字摘录），
原始日志在 `evidence/`：

| 文件 | 内容 |
|---|---|
| `evidence/alembic-20261127.log` | `scripts/verify_alembic.py` 原始输出 |
| `evidence/pytest-20261127.log` | `pytest -q` 原始输出 |
| `evidence/mutation-check-20261127.log` | `scripts/mutation_check.py` 原始输出 |
| `evidence/selftest-setup-sh-20261127.log` | `bash setup.sh` 原始输出 |

测试文件与验收标准的对应关系：

| 测试文件 | 验收标准 | 测试数 |
|---|---|---|
| `tests/test_ac1_alembic.py` | AC1 | 3 |
| `tests/test_ac2_defaults.py` | AC2 | 8 |
| `tests/test_ac3_unique.py` | AC3 | 7 |

## 变异自证

`scripts/mutation_check.py` 证明测试不是恒真：

- A 相：原迁移跑全量 pytest，exit 0。
- B 相：复制整仓，只删迁移里空间单元编号唯一索引
`uq_space_unit_site_code_alive`，跑 `tests/test_ac3_unique.py`，
期望 exit!= 0（重复插入不再被拒绝，AC3 断言变红）。
- C 相：原迁移重跑全量 pytest，exit 0。
- 全程不改仓内迁移文件，前后 SHA256 打印核对。

实测：MUTATION CHECK: PASS。原始输出见
`evidence/mutation-check-20261127.log`。

## 对接点（依赖 S2-INFRA，可先用接口桩或 mock）

- 本样品不依赖任何 S2-INFRA 的真实接口：数据库 URL 用环境变量
`ALEMBIC_SQL_URL` 覆盖，默认指向本地 SQLite 文件
（`migrations/alembic.ini` 的 `sqlalchemy.url`）。
- 落库到现有 PostgreSQL 时：同一份迁移可直接用，
`postgresql_where` 已与 `sqlite_where` 写成同一条件；
`counts_for_occupancy` 的 server_default 可按上文改为 CASE 表达式。
- 真实库迁移、CI 接入与生产部署须中标后另行授权与对接，
本样品不做任何真实库操作。

## 已知限制

- 样品只覆盖本单范围（两张表 + 一条迁移 + 三条验收标准），
不含业务接口、前端与小程序。
- 验证在临时 SQLite 上跑，不代表已在 PostgreSQL 16 上跑过；
PG 上的实测须在中标后的集成环境里补。
- 设施字段用 SQLAlchemy `JSON` 类型；PostgreSQL 落库时
如需 jsonb，须核心团队确认后改类型。
- `rentable_area` 与 `area` 用 Numeric(10, 2)（平方米，两位小数），
超大面积或更多小数位须核心团队确认。
