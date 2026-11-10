# ADR-057: 回测 DDD 仓储与单一写者收敛（承接 ADR-052 被搁置子项）

## Status

Proposed（2026-11-10 起草，待 owner 评审）

> owner 已批准的是「按 `ADR-052:21` 归档分支收口 A6」这一**方向**；本 ADR 记录的是被搁置子项（DDD 仓储适配 / 停旧写）的**独立设计决策**，方案未定、无任何实现落地，故按仓库惯例定 `Proposed`（演进层 ADR-047~050 及起草期的 055/056 同此体例；`Accepted` 在本仓库均伴随批准并执行）。

> **与既有规划的关系**：本 ADR 承接 `ADR-052` Decision 2 的「`SQLAlchemyBacktestRepository` 改映射 `backtest_history`」子项与 Decision 3 尚未落地的「停旧写」；双轨纪律沿用 `ADR-005` / `ADR-028`，降级可见沿用 `ADR-042`，前端分层沿用 `ADR-054`。排期挂 V0.4 / `docs/QUANT-EVOLUTION.md` Q2-1。

## Context

### 1. 双轨现状（2026-11-10 实测）

| 轨 | 入口 | 存储 | 当前状态 |
| --- | --- | --- | --- |
| A（生产活路径） | `src/store/modules/quant-backtest.ts` → `/api/backtrader/*` → `save_history()` | `backtest_history` | A4 已由真实行情 + 真实 backtrader 引擎产生第 1 行真实记录（`bt_a4_real_20261109230647_000001sz`），A5 按同 ID 端到端复查 `A5_PASS 17/17` |
| B（DDD） | `/api/backtest/*` 六端点 → `SQLAlchemyBacktestRepository` | `quant_backtests` / `orders` / `positions` | 44 行测试夹具已归档（44→0，保留空表 / DDL / 6 索引）；**六端点仍可写该表** |

### 2. A6 ② 被运行时证据证伪，而非实现难度

在**生产库一致副本**上做构造 / 查询探针（`A6_STEP2_REMAPPING_NOT_SAFE`），得到 6 个可复现阻塞点：

| # | 阻塞 | 运行时证据 |
| --- | --- | --- |
| 1 | 8 个仓储必需字段在 `backtest_history` 不存在 | `TypeError: 'commission' is an invalid keyword argument for BacktestHistory`；逐字段实测 11 接受 / 8 拒绝（`commission` / `final_value` / `initial_capital` / `max_drawdown_duration` / `name` / `status` / `total_trades` / `updated_at`） |
| 2 | 状态机查询无列 | `list()` 的 `WHERE status` → `no such column: status`；ORM 层 `AttributeError: no attribute 'status'` |
| 3 | 主键模型冲突 | `NOT NULL constraint failed: backtest_history.id`（VARCHAR 主键）；对照组在 `quant_backtests` 补齐必填列后 `id=NULL` 自增为 46（INTEGER 自增主键） |
| 4 | 契约测试面 | 3 个 repository 单测共 **43 处断言**引用 legacy-only 列，与验收 `AC-A4`「nodeid 新增红 = 0」冲突 |
| 5 | 数值口径 | `entities.py` 对 `>1` 指标按 `/100` 归一，而 `backtest_history` 存小数绝对值；`ADR-052:23` 禁止「顺便改口径」 |
| 6 | 双写风险 | `save_history()` 的 500 条修剪 + 两套 Session → 双写互删 |

根因：`backtest_history` 是**结果快照**（VARCHAR 主键 / 30 列 / 无状态机），`Backtest` 是**可执行任务**（INTEGER 自增 / 22 列 / 带生命周期），二者不是同一数据模型。`ADR-052:21`「domain 模型不变 + infrastructure 换表」与 `:39`「纯加法、不动既有列语义」在代码事实下互斥。

### 3. A6 已按 ADR-052 自带的归档分支收口

`ADR-052:21` 允许「详情表**或归档**，以 orders/positions 是否有独立消费方定」；实测两表均 0 行 → **归档分支成立**。A6 ① 即归档落地：44 行夹具备份后清理（`A6_STEP1_PASS 12/12`），整库快照 + 44 行 JSON/CSV 归档 + 44 条回滚 SQL + 回滚演练 5/5 PASS，逐条「SELECT 预检 → 夹具特征校验 → DELETE → 回查」单事务；清理后全链零回归（pytest 8856 / 89 红不变、串行 vitest 3277 / 0 红、A5 复查仍 17/17）。**不改映射不等于违背 ADR-052**。

### 4. 仍未解决的问题

- `ADR-052` Decision 3「停旧写」未落地：`/api/backtest/*` 六端点仍可写已清空的 `quant_backtests`，未来被调用会产生**新夹具行**。
- `quant_backtest_comparisons` 1248 行疑似夹具；`data/db_catalog.json` 的 `tables[]` 仍记 `quant_backtests rows:44`（门禁不校验该字段）。二者均在 A6 范围外，未动。
- 上述两点若不在设计阶段定归属，收敛完成后会再次出现「两处真相源」。

## Decision（候选，待 owner 裁决）

**D0 · 已批准且已执行，不属于本 ADR 的决策范围**：按 `ADR-052:21` 归档分支收口 A6；不改 `SQLAlchemyBacktestRepository` 映射、不改 domain、不改 DDL、零源码改动；`AC-A4` 已 `ZERO_REGRESSION`。

| # | 候选 | 内容 | 代价 / 与验收关系 |
| --- | --- | --- | --- |
| **D1（推荐）** | **单一写者 + 只读适配层** | 把 `/api/backtest/*` 写路径收敛到现有 `save_history()`；DDD 仓储退化为 `backtest_history` 的只读适配器；按「双写对拍 → 切读 → 停旧写 → 删旧路径」逐步执行，每步独立可回滚 | 是 `ADR-052` Decision 3「停旧写」的正解；需治理 6 端点 + 13 处 handler、两套 Session、500 条修剪，并补新契约测试。属独立项目（V0.4），不是 A6 的一行改动 |
| D2 | **纯加法补列硬做** | 给 `backtest_history` 补 8 列，重写 43 处断言，出数值口径对拍说明 | 与 `AC-A4`「零新增红」、`ADR-052:23`「禁止顺便改口径」、`:39`「纯加法/不改列语义」冲突，须 owner **显式放宽验收**；不推荐 |
| D3 | **最小止血（可作为 D1 的前置）** | 先用写门禁 / 显式 deprecation 阻止六端点再写入 `quant_backtests`，防止新夹具再生；数据模型不动 | 零 DDL、风险最低，但只解决「新夹具」，不解决「单一写者」；可作为 D1 第 0 步 |

**本 ADR 在批准前不产生任何代码、DDL 或生产数据改动。** 批准范围须写明：是否允许调整 domain 实体、是否允许放宽 `AC-A4` 的断言基线、是否允许出数值口径对拍说明。

### 验收口径（沿用，不得放宽而不留痕）

1. `AC-A4`：backtest app 契约测试 nodeid 级对照**新增红 = 0**。
2. 数值口径零变化；确需变化时先出双写对拍说明（`ADR-052:23`）。
3. 每步独立可回滚 + 备份先行（整库快照 + 回滚 SQL + 回滚演练），沿用七步对拍协议（`ADR-052:22`）。
4. 下线能力按出口全量清点：后端 controller + service、前端 API / composable / 组件、router 注册、README / PRD。
5. 门禁全链：四道规则门禁 + 全量 ruff + `vue-tsc` / eslint / build / chunk gate + `check-new-any --cached` + 前端门禁；全量 pytest 与**串行**全量 vitest 零回归。

## Consequences

- **正面**：若批准 D1，则真正落地 `ADR-052` Decision 3 的单一写者，解锁 Q2-4 读模型试点与 backtest 瘦身；六端点写门禁可立即杜绝新夹具。
- **负面**：D1 触及在用的回测写路径与 domain 契约；D2 会引入列语义变化与断言重写；两者都需要独立排期，不能塞进 A6 闸门后顺手做。
- **缓解**：候选 D3 先行止血；每步可回滚 + 备份先行 + 行为锁；本 ADR 保持 `Proposed` 直到设计评审完成。
- **不做**：不借收敛重命名表 / 改 API 前缀；不改 `backtest_history` 既有列语义；不在未获批准时清理 `quant_backtest_comparisons` 或刷新 `data/db_catalog.json`。

## 待决问题（评审时逐条裁决）

| # | 待决问题 | 依据 |
| --- | --- | --- |
| 1 | D1 / D2 / D3 选哪个，D3 是否作为 D1 第 0 步 | 本 ADR Decision 表 |
| 2 | 6 个阻塞点逐项处置：8 字段 / `status` / 主键 / 43 处断言 / 数值口径 / 双写 | Context §2 |
| 3 | domain 模型是否允许调整（放宽 `ADR-052:21`「domain 不变」） | `ADR-052:21`、`:39` |
| 4 | `AC-A4`「零新增红」与重写断言如何共存；由谁批准放宽 | 计划书 `AC-A4` |
| 5 | 数值口径两套解释是否出对拍说明、以哪一轨为准 | `ADR-052:23` |
| 6 | 六端点 + 13 处 handler 的治理顺序与「停旧写」判据 | `ADR-052:22` |
| 7 | `save_history()` 500 条修剪 + 两套 Session 的归并方案 | Context §2 #6 |
| 8 | 每步回滚物：整库快照 / 回滚 SQL / 回滚演练如何复用 A6 既有机制 | `ADR-052:22`、A6 ① |
| 9 | `quant_backtest_comparisons` 1248 行与 `db_catalog.json` 归属（是否纳入本 ADR） | Context §4 |
| 10 | 与 V0.4 / `QUANT-EVOLUTION.md` Q2-1 的排期挂载 | 计划书、Q2-1 |
| 11 | 归档分支落地后（空表 / DDL / 6 索引保留）如何防止新夹具再生 | Context §4 |
| 12 | 新契约测试范围与「完成」定义（读侧 / 写侧 / 双轨对拍） | `AC-A4` |

## 执行结果

（待批准；本 ADR 目前零代码、零 DDL、零生产数据改动。）

> **证据说明**：A6 证伪与清理的可复现探针、归档、回滚演练、零回归对照保存在本机桌面 `ART-backups-2026-11-09\a6-cleanup\`（不入库）；关键数字与运行时错误已直接写入本 ADR Context，避免依赖不入库路径。全过程未伪造登录态、未手写任何指标。

> 关联：`ADR-052`（回测结果单一事实源，2026-11-10 已追加「执行结果（归档分支收口）」章节）、`ADR-005` / `ADR-028`（双轨纪律）、`ADR-042`（降级必须可见）、`ADR-054`（前端分层）、`docs/NEXT.md`、`docs/QUANT-EVOLUTION.md` Q2-1。
