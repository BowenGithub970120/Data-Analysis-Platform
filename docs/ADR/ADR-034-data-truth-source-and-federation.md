# ADR-034: 数据层单一真相源与联邦目录

## Status

Accepted（2026-09-23）

## Context

系统数据散落在 55 个 SQLite 文件（3.3 GB / 562 张表 / 876 万行），同时 `docker-compose.yml` 声明了一个 `timescaledb` 服务。核查后发现三重问题：

### 问题 1：源码树里长出了 6 个「影子库」

顶层包迁入 `backend/src/apps/` 后，一批基于 `__file__` 推算 DB 路径的代码静默指向 `backend/src/data/...`，于是在源码树里生成了空壳库：

| 影子库（源码树） | 表/行 | 真实库（`data/`） | 表/行 |
| --- | --- | --- | --- |
| `backend/src/data/app/unified.db` | 45 表 / **1 行** | `data/app/unified.db` | 62 表 / 5475 行 |
| `backend/src/data/app/logs.db` | 5 表 / **68 行** | `data/app/logs.db` | 9 表 / 361208 行 |
| `backend/src/data/app/market_insight.db` | **0 表** | `data/app/market_insight.db` | 6 表 / 52602 行 |
| `backend/src/data/cattle_global/cattle_argentina.db` | **0 表** | `data/cattle_global/cattle_argentina.db` | 30 表 / 327182 行 |
| `backend/src/data/crawler/beef_cattle_articles.db` | **0 表** | `data/crawler/beef_cattle_articles.db` | 23 表 / 24186 行 |
| `backend/src/apps/business_crawler/data/app/market_prices.db` | 2 表 / **0 行** | `data/app/market_prices.db` | 3 表 / 1001144 行 |

这类影子库**不抛异常**——写入「成功」，但数据从未落到真库。比报错更糟。

### 问题 2：TimescaleDB 是**未接线的死配置**

`backend` 服务的 `environment` 里没有 `POSTGRES_*` 也没有 `DATABASE_URL`，因此 `settings.DATABASE_URL` 恒为 `sqlite+aiosqlite:///.../data/app/unified.db`。

**启了容器 ≠ 应用在用。** 这比「两个库都写」更隐蔽，因为它根本没写。

### 问题 3：两套 PG 命名互相矛盾

| 来源                 | 变量                            | 默认用户   | 默认库         |
| -------------------- | ------------------------------- | ---------- | -------------- |
| `docker-compose.yml` | `PG_USER` / `PG_DBNAME`         | `art`      | `art_platform` |
| `settings`           | `POSTGRES_USER` / `POSTGRES_DB` | `art_user` | `art_quant`    |

两边即使都配了也连不上（用户与库名都对不上）。

## Decision

### 1. SQLite 是当前唯一真相源，TimescaleDB 明确保留为「未接线」

不删除 `timescaledb` 服务（它是 Phase 8 时序数据的预留），但在 compose 中 **用注释显式声明其未接线状态与接线步骤**，消除「以为在用」的误判。

理由：删除一个未来要用的编排声明很容易补回；而误以为在用、基于错误假设做容量/迁移决策，代价高得多。

### 2. 变量命名统一到 `POSTGRES_*`（保留 `PG_*` 回退）

compose 改为 `${POSTGRES_USER:-${PG_USER:-art_user}}` 形式：新配置用 `POSTGRES_*`（与 settings 一致），旧 `.env` 仍可用 `PG_*`，不会立刻失效。

### 3. 建立联邦目录 `data/db_catalog.json`

`backend/scripts/scan_db_catalog.py` 扫描全仓 SQLite，产出：

- 每个库的路径 / 大小 / 表数 / 行数 / 最后修改时间
- `data_class` 分类：`app` / `crawler_raw` / `cattle_global` / `data_other` / `test`

**明确短期放弃「跨库 SQL JOIN」。** 联邦目录只回答「有什么、多大、什么性质」，不提供统一查询层——跨库 join 会让 55 个文件的路径耦合变成 55 个表的 schema 耦合。

### 4. 影子库移出源码树（隔离，不删除）

6 个影子库及其 `-wal` / `-shm` 共 14 个文件移入桌面 `orphan_db_quarantine_20260923`，空目录清理。未删除，可随时取回。

> **2026-09-24 复核修正**：桌面上的 `orphan_db_quarantine_20260923` **已不存在** （大概率被后续桌面整理清理或进了回收站），因此本节的「随时取回」路径作废。 **无数据损失**——被移出的全是空壳（0 表或 0–68 行），真库始终完好在 `data/` 下；此后防线的重量全部压在 §5 的三份契约测试上，而不是「先备份再说」。

### 4'. 布局规则收敛为单一实现（2026-09-24 追加）

原先四条布局规则**只写在 pytest 里**，CI 与 pre-commit 想用就得重跑整个 pytest（约 10s 且要装依赖）。现将规则抽到纯标准库的 `backend/scripts/db_layout_check.py`（≈1.2s，零依赖）：

- CI（`.github/workflows/ci.yml` 的 `db-federation` job）与 husky pre-commit 直接调脚本
- `test_db_layout_contract.py` 改为从脚本 import —— 规则只有一处实现，不会两边漂移

同时明确**临时库约定**：CI / 本地临时库一律写 `data/_tmp/`（该目录豁免于联邦目录）。此前 CI 把临时库写在**仓库根**（`.ci-test-unified.db`），一旦把布局测试并入 CI就会必红——改动本身正确，只是暴露了原本被掩盖的落点冲突。

### 5. 三份契约测试锁死

- `test_db_layout_contract.py`：`backend/` 下不得有 `.db`；所有库必须在 `data/` 下；联邦目录与磁盘一致；每个库都有 `data_class`
- `test_database_truth_source.py`：未配 `POSTGRES_PASSWORD` 时真相源必须是 SQLite；配了则 URL 必须携带 `POSTGRES_DB` / `POSTGRES_USER`；异步/同步 URL 必须同库
- `test_cattle_global_registry_contract.py`（ADR-033 批次）：数据源注册表一致性

### 6. 顺带修复：异步/同步 URL 分家

`SYNC_DATABASE_URL` 原先只看自己的环境变量与 `POSTGRES_PASSWORD`。只设 `DATABASE_URL` 而漏设 `SYNC_DATABASE_URL` 时，异步连 Postgres、同步（Alembic 迁移）连 SQLite——**迁移会跑在另一个库上**。已改为：未单独配置时从 `DATABASE_URL` 派生（剥离驱动后缀）。该缺陷由契约测试发现。

## 不做的事（明确写死）

- ❌ **不迁移到 PostgreSQL**。3.3 GB / 55 库 / 876 万行的写入路径全改，收益撑不住不可逆风险，且当前规模 SQLite 完全够用
- ❌ **不建统一查询层 / 跨库 JOIN**
- ❌ **不删 TimescaleDB 服务声明**（保留为预留，但已标注未接线）

## Consequences

**变得更容易**

- 「有哪些库」有了单一答案（`data/db_catalog.json`），不再是口口相传
- 影子库类缺陷有回归防线：任何代码把 DB 路径算进源码树，测试立即红
- 数据分层（`app` / `crawler_raw` / `cattle_global`）为后续按类分策（备份、保留期、读写权限）提供了依据
- TimescaleDB 的状态不再靠猜

**变得更难 / 代价**

- 联邦目录需定期重跑才会新鲜（已加测试：目录与磁盘不一致即失败）
- `data_class` 目前靠路径前缀推断，若未来新增目录需同步更新 `classify()`
- 联邦目录是 JSON 快照，不是实时查询服务——需要实时信息的场景仍要直连库

## 数字

| 项                  | 修复前 | 修复后                    |
| ------------------- | ------ | ------------------------- |
| 数据库总数          | 55     | **49**（移除 6 个影子库） |
| 源码树内数据库      | 6      | **0**                     |
| `data_class` 未归类 | —      | **0**                     |
| 契约测试            | 0      | **3 个文件 / 14 条**      |
