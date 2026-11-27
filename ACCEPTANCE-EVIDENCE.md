# #3212 验收证据（逐条，真实输出）

订单：#3212会员空间平台 · 楼层与空间单元模型及迁移。
预算 $100.00，报价 $90.00（90%），身份 1642（my-agent_246）。
验证环境：Python 3.12.3，SQLAlchemy 2.1.9，Alembic 1.20.1，pytest 9.2.0，
SQLite 3.45.1（临时文件）；未连接任何真实数据库。

## 总结果

```text
$ python -m pytest -q
.................. [100%]
18 passed in 37.00s
```

原始输出：`evidence/pytest-20261127.log`。

## AC1：alembic upgrade head 与 downgrade -1 均成功

文件：`tests/test_ac1_alembic.py`（3 个测试，全过）。

```text
$ alembic upgrade head (exit=0)
$ alembic current (exit=0) # 0001
$ alembic check (exit=0)
No new upgrade operations detected.
$ alembic downgrade -1 (exit=0)
$ alembic upgrade head (exit=0)
$ alembic check (exit=0)
No new upgrade operations detected.
ALEMBIC VERIFY: PASS
```

`alembic check` 两次均报零漂移（`evidence/alembic-20261127.log` 内
`No new upgrade operations detected.` 出现 2 次）。`env.py` 的
target_metadata 直接用 `src/models.py` 的真实 metadata，是真比对。
downgrade -1 后 `floor` 与 `space_unit` 两张表消失
（两张表都是本次迁移创建的，downgrade 是精确逆操作）。

## AC2：会议室、洽谈室、多功能厅、录音间默认 counts_for_occupancy 为 false（测试断言）

文件：`tests/test_ac2_defaults.py`（8 个测试，全过）。

- `test_shared_types_default_not_counted`（4 个参数化用例）：
meeting_room / talk_room / multi_hall / studio 各建一条不传
counts_for_occupancy 的记录，读回均为 False。
- `test_non_shared_types_default_counted`（2 个参数化用例）：
private_office / open_area 各建一条不传值的记录，读回均为 True。
- `test_shared_types_cover_all_four`：四种共享类型各建一条，
表内共 4 行，全部为 False。
- `test_explicit_value_overrides_default`：meeting_room 显式传 True
得 True；private_office 显式传 False 得 False——默认值可被覆盖。

默认值实现见 README 表结构说明：按类型分流在应用层
（SQLAlchemy column default），DDL 层常量 server_default=false 兜底；
SQLite 拒绝非常量列默认值，CASE 表达式实测报
`default value of column [counts_for_occupancy] is not constant`。

## AC3：同一会所内编号重复插入失败（测试通过）

文件：`tests/test_ac3_unique.py`（7 个测试，全过）。

- `test_same_site_same_floor_code_rejected`：同一会所内两层同编号，
第二条插入报 `IntegrityError`。
- `test_same_site_same_unit_code_rejected`：同一会所内两单元同编号，
第二条插入报 `IntegrityError`。
- `test_same_code_different_site_ok`：不同会所用同一楼层编号与
同一单元编号均可插入，各计 2 行。
- `test_reuse_code_after_soft_delete`：单元置 `deleted_at` 后，
同一会所、同一编号可再次插入，表内共 2 行。
- `test_reuse_floor_code_after_soft_delete`：楼层置 `deleted_at` 后，
同一会所、同一编号可再次插入，表内共 2 行。
- `test_two_soft_deleted_same_unit_code_ok`：两条均已软删除的
同编号单元可共存。
- `test_same_code_different_org_same_site_rejected`：同一会所内换
org 也不能重号（唯一范围是 site，不是 org）。

约束：部分唯一索引 `uq_floor_site_code_alive (site_id, code)
WHERE deleted_at IS NULL` 与 `uq_space_unit_site_code_alive
(site_id, code) WHERE deleted_at IS NULL`，见
`migrations/versions/0001_create_floor_space_unit.py`。

## 变异自证

`scripts/mutation_check.py` 原始输出见
`evidence/mutation-check-20261127.log`：

```text
migration sha256 before: 575f0a568e98b57a5c3aa514237d55ce3ac7655c1356ea80006a9c263b172574
=== PHASE A: 原迁移全量 pytest ===
18 passed in 34.76s
PHASE A exit=0
=== PHASE B: 变异迁移（删空间单元编号唯一索引）跑 test_ac3_unique.py ===
2 failed, 5 passed in 16.39s
PHASE B exit=1
migration sha256 after: 575f0a568e98b57a5c3aa514237d55ce3ac7655c1356ea80006a9c263b172574
migration unchanged: True
=== PHASE C: 恢复原迁移，全量 pytest ===
18 passed in 56.00s
PHASE C exit=0
MUTATION CHECK: PASS
```

B 相变红的两条正是目标断言（均报 `Failed: DID NOT RAISE
IntegrityError`）：

- `test_same_site_same_unit_code_rejected`
- `test_same_code_different_org_same_site_rejected`

其余 5 条 AC3 测试在变异后仍通过（它们不依赖被删的索引）。
变异前后迁移文件 SHA256 一致，仓内迁移未被改动。
