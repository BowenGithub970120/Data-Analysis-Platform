# migrations/ —— 唯一允许建表的地方（ADR-036）

> 这是 **G02 造壳** 的产物：目录约定 + 记账表 + runner + 测试库空跑。 **业务代码一行没改**（249 处 `CREATE TABLE` 还在原地，见 `docs/migrations/schema-diff.md`），所以现在跑 runner 对生产库是 no-op。它的价值在于让后面那 10 人日 🔴 可以「一批一个库」地迁，中途随时停。

## 目录约定

```
backend/src/db/migrations/
├── README.md                 ← 本文件
├── __init__.py
├── runner.py                 ← runner 实现（含 schema_migrations 记账表 DDL）
└── <库键>/                    ← 一个库一个目录（懒创建，现在还没有）
    ├── 0001_<小写名>.sql
    └── 0002_<小写名>.sql
```

### 库键 = `data/` 下的相对路径去掉 `.db`

| 库文件 | 库键 | 迁移目录 |
| --- | --- | --- |
| `data/app/unified.db` | `app/unified` | `migrations/app/unified/` |
| `data/cattle_global/unified.db` | `cattle_global/unified` | `migrations/cattle_global/unified/` |
| `data/cattle_fao.db` | `cattle_fao` | `migrations/cattle_fao/` |
| `data/cattle_global/cattle_fao.db` | `cattle_global/cattle_fao` | `migrations/cattle_global/cattle_fao/` |

**为什么不用文件名当键**：`unified.db` / `cattle_fao.db` / `cattle_korea.db` / `cattle_mexico.db` / `cattle_paraguay.db` 共 5 组在多个子目录下同名（`cattle_paraguay.db` 有 3 份）。这是已实证的坑 —— A06 恢复演练按文件名匹配时出现过跨库假"缺失表"。按路径镜像既不会撞名，也让 `migrations/` 与 `data/` 一眼对得上。

## 怎么用

```bash
# 1) 只读状态：每个库已应用 / 待应用 / 问题
python backend/scripts/migrate.py --status

# 2) 空跑（默认行为，不写任何库）
python backend/scripts/migrate.py

# 3) 真正执行 —— 唯一的写入口，且必须给出**路径**（不接受仅有文件名）
python backend/scripts/migrate.py --apply --db data/app/unified.db
```

`--db` 只收**库文件路径**（相对仓库根或绝对）。`--db unified` 会被拒绝：5 组同名库，只给文件名无法判断打哪个库。记账表里会记下**解析后的绝对路径**，事后可以自证"这条迁移打到了哪个库"。

## 怎么加一个迁移

1. 在对应库键目录下新建 `NNNN_小写名.sql`（`NNNN` 四位、从 `0001` 起、**只增不改**）。
2. 只写 DDL/DML。**每条语句以分号结尾**（缺了会报错，不猜作者意图）。
3. **不要写** `BEGIN` / `COMMIT` / `ROLLBACK` / `SAVEPOINT` / `PRAGMA` / `VACUUM` / `ATTACH` / `DETACH` —— 前几项事务由 runner 独占（否则会出现「DDL 生效了但没记账」），后几项要么无法进事务、要么会越界访问别的库。runner 会直接拒绝并说明原因。
4. 空跑看计划 → `--apply` 执行。
5. **已应用的迁移不可修改**：内容一变 sha256 就不一致，runner 会报错拒绝继续。要改就新增一个迁移 —— 改历史等于让不同环境的 schema 悄悄分叉。

## 安全姿态（对照安全审计 MUST 清单）

| MUST | 约束 | 怎么验证 |
| --- | --- | --- |
| 08 | 默认 dry-run；**绝不在启动时自动执行** | `check_not_auto_wired()` + `test_runner_is_not_referenced_by_boot_path` |
| 09 | `--db` 按**路径**寻址，拒绝 basename；记账记绝对路径 | `TestNormalizeDbArg` 5 条 |
| 10 | **单事务原子性，禁用 `executescript`**：`BEGIN IMMEDIATE` → 逐条 `execute` → 记账 → `COMMIT` | `test_failure_rolls_back_everything` |
| 11 | **锁内复检**（拿锁后再读记账表）+ `version` 主键唯一 | `test_in_lock_recheck_skips_already_applied` |
| 13 | 文件名严格契约；已应用迁移校验和不可变；非 `.sql` 文件只 WARN 不执行 | `TestConvention` / `test_non_sql_file_is_a_note_not_an_error` |
| **14** | **并存版本权威护栏**：目标库若已有 `alembic_version` 或非零 `PRAGMA user_version` → **拒绝 apply**（两套版本权威各说各话，比没有迁移框架更难判断"这库是第几版"） | `TestVersionAuthorityGuard` 4 条 |
| 15 | 语句 denylist（PRAGMA/VACUUM/ATTACH/DETACH/事务控制） | `TestForbiddenStatements` 8 条 |
| 16 | 符号链接拒绝；迁移树与库路径都做包含性校验 | `test_symlink_is_rejected` / `TestNormalizeDbArg` |
| 17 | 计划/已应用/跳过/失败计数 + 每条迁移 INFO（版本 + 库路径 + 耗时） | `test_cli_dry_run_then_apply_end_to_end` |

> 已知限制（**响亮**，不静默）：一行里写两条 SQL 会被切分器当成一个语句块 ——执行时报错并提示"请每条语句单独成行"，绝不会只跑一半。

## 它在整个链条里的位置

```
埋指标(C03 ✅) → 连接模型(D01 ✅ 开关 / D03-D04) → 执行器/子进程(E) → DDL 收口(G ← 本目录) → UoW(H) → 三进程(J)
```

- **G02（本任务）**：骨架。业务代码照旧建表，谁先跑谁定 schema。
- **G01（已完成）**：`docs/migrations/schema-diff.md` —— 249 个建表点、148 张表、41 个非空库；同名表 40 张、其中 14 张**代码内部列集就不一致**。结论是**有条件 go**，按库分 3 批；真正阻塞收口的是"同名表在多国库里形状不同"必须先裁决。
- **G03**：双写开关期 —— 业务的 `CREATE TABLE` 保留，`assert_schema_version` 只 warn。
- **G04×N**：按库分批真正迁走建表点，每批 1.0 人日 🟡，中途可停。
- **终态**：业务代码禁 DDL，`backend_gate.py` 的 DDL 规则 0 容忍、不走基线。
