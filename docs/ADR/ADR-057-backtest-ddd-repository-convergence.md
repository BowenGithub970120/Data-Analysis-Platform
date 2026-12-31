# ADR-057: 回测 DDD 仓储与单一写者收敛（承接 ADR-052 被搁置子项）

## Status

Proposed（2026-11-10 起草；**D1 / D2 方案仍待 owner 评审**）。2026-11-11 按 owner「把剩余未做完的全部完成」授权，先行执行 **D3 最小止血**与两项数据收尾，详见文末「执行结果」章节。

> **状态边界（重要）**：D3 的执行是**运营止血**，不是对 D1「单一写者 + 只读适配层」或 D2 的设计批准。domain 模型、`AC-A4` 验收基线、数值口径三项均**未被放宽**；本 ADR 的设计决策部分仍为 `Proposed`，D1 继续挂 V0.4 独立项目。按仓库惯例，`Accepted` 须伴随方案批准并执行（演进层 ADR-047~050 及起草期的 055/056 同此体例）。

> owner 已批准的是「按 `ADR-052:21` 归档分支收口 A6」这一**方向**；本 ADR 记录的是被搁置子项（DDD 仓储适配 / 停旧写）的**独立设计决策**。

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

### 4. 起草时仍未解决的问题（2026-11-11 已按下表处置）

| # | 起草时状态 | 2026-11-11 处置 |
| --- | --- | --- |
| 4-1 | `ADR-052` Decision 3「停旧写」未落地：`/api/backtest/*` 六端点仍可写已清空的 `quant_backtests`，未来被调用会产生新夹具行 | **D3 已落地**：4 个写端点（create / run / cancel / delete）handler 首条语句 `_reject_ddd_write()` → 410 Gone；6 条路由保留、2 个 GET 不受影响；9 条契约锁 `9 passed`。注意这只是**端点级止血**，不等于 D1 的「单一写者」收敛 |
| 4-2 | `quant_backtest_comparisons` 1248 行疑似夹具 | **已按七步协议清理为 0 行**：只读审计确认 1248/1248 均为 `user_id='test-user-123'`、`comparison_type='metrics'`、`is_public=0`、`is_favorite=0`、ID 前缀 `cmp-`；整库一致快照 + 1248 行 JSON/CSV 归档 + 1248 条单行回滚 SQL + 副本回滚演练 1248/1248 逐字段一致 + 单事务逐条「预检 → 特征校验 → DELETE → 回查」；`QBC_STEP1_PASS 12/12`。保留空表 / DDL / 3 索引 |
| 4-3 | `data/db_catalog.json` 的 `tables[]` 仍记 `quant_backtests rows:44` | **已重扫刷新**：备份原件后用 `backend/scripts/scan_db_catalog.py` 重扫，`quant_backtests=0`、`quant_backtest_comparisons=0`、`backtest_history=1`；路径集合 40→40 不变，`db_layout_check` 四条规则全绿。已确认该门禁只读 `path` / `data_class`，不读 `rows` |

- 三项均为**数据/端点级止血**，未触及 domain 模型、未新增 DDL、未改 API 前缀；「两处真相源」的设计层收敛仍归 D1 / V0.4。

### 5. 2026-11-11 复核新增证据（D1 评审用，本批只读不改）

本批为 D1 评审补做了一次**只读出口清点**（未改任何代码），得到三组与起草时假设**不一致**的事实。起草时 ADR-052 依据的「13 处 handler」是估计值，实际清点结果如下。

#### 5.1 DDD 轨的真实消费面比预估小，但读侧**确有一个**生产消费方

| 出口类型 | 清点结果 | 说明 |
| --- | --- | --- |
| 前端**写**调用 | **0** | 全仓 `src/**` 无任何指向 `/api/backtest/*` 的写请求 |
| 前端**读**调用 | **2**（同一文件） | `src/api/dashboard.ts`：`getBacktestCount()` → `GET /api/backtest/?page=1&page_size=1`；`getRecentBacktests()` → `GET /api/backtest/?page=1&page_size=5`。二者经 `API_PREFIX.BACKTEST`（`src/config/app.config.ts:66`，注释即「回测管理（DDD 轨道：CRUD 端点）」）拼接，**字面量搜索会漏掉**，须按常量前缀追 |
| 后端内部调用方 | **3 文件** | `api/controllers.py`（6 处 DI）、`application/command_handlers.py`、`application/query_handlers.py`。**无跨 app 引用** |
| DDD `handle_*` 方法 | **9**（非 13） | command 4（`handle_create_backtest` / `handle_run_backtest` / `handle_cancel_backtest` / `handle_optimize_backtest`）+ query 5（`handle_get_backtest` / `handle_list_backtests` / `handle_get_backtest_trades` / `handle_get_backtest_equity_curve` / `handle_compare_backtests`）。`handle_optimize_backtest` **无对应 HTTP 端点**（只在 application 层存在） |

**评审含义**：D1 的治理面比 ADR-052 预估的「6 端点 + 13 处 handler」小——真实 handler 面是 9 个 `handle_*` + 6 个端点，且写侧前端零调用。但**读侧不是零消费**：仪表盘确实在读 DDD 轨，因此 D1 不能按「删旧路径了事」处理，必须先解决读源对齐。

#### 5.2 读源不一致：仪表盘读的是已清空的表，真实回测在另一张表

生产库 `data/app/unified.db` 只读实测（2026-11-11）：

| 表 | 行数 | 性质 |
| --- | --- | --- |
| `quant_backtests`（DDD 轨） | **0** | 44 行夹具已归档 |
| `backtest_history`（生产活路径） | **1** | 真实 A4 记录 `bt_a4_real_20261109230647_000001sz`（29 列，平安银行 000001.SZ / 双均线交叉策略） |
| `quant_backtest_comparisons` | 0 | 1248 行夹具已归档 |

链路：仪表盘 → `GET /api/backtest/` → `SQLAlchemyBacktestRepository.list()` → **`quant_backtests`**。而真实回测由 `/api/backtrader/run` → `save_history()` 写入 **`backtest_history`**，其读出口是 `GET /api/backtrader/history`。

**后果**：仪表盘「回测总数」恒为 0、「最近回测」恒为空，而库里确有 1 条真实回测。须说明的是，这不是 V0.3 清夹具引入的新缺陷——清夹具前该处读的是 44 行**假**数据，清夹具后读 0 行，**两种状态都不正确**；V0.3 只是把「假的大数」变成了「诚实的 0」，未让情况变坏。缺陷本体是**读源与写源分属两表**这一既存结构问题，已登记为 `D-A6-01`（`docs/NEXT.md`），修复归 D1「切读」步。

#### 5.3 两表列结构差异量化（供 D1「切读」步评估字段语义）

`quant_backtests` 22 列 / `backtest_history` 29 列，**共有 13 列**（其中仅 `id` 类型不同：INTEGER 自增 vs VARCHAR 快照 ID），**DDD 侧独有 9 列**：`commission` / `final_value` / `initial_capital` / `max_drawdown_duration` / `name` / `result_json` / `status` / `total_trades` / `updated_at`；**快照侧独有 16 列**：`alpha` / `beta` / `calmar_ratio` / `relative_return` / `benchmark_symbol` / `benchmark_returns_json` / `returns_json` / `timestamps_json` / `summary_json` / `stock_code` / `stock_name` / `strategy_name` / `strategy_type` / `asset_type` / `note` / `volatility`。

其中 **`status` 只存在于 DDD 侧**，`backtest_history` 是结果快照、**无状态机列**——这正是 Context §2 阻塞点 #1/#2 的根因，也是 D1「切读」必须显式处理的字段映射缺口（见风险登记 R-01）。反之快照侧独有的 `alpha` / `beta` / `calmar_ratio` / `relative_return` / `benchmark_*` 是 DDD 侧**没有**的分析维度，切读后读能力对 `performance` 页**增强**。

## Decision（候选，待 owner 裁决）

**D0 · 已批准且已执行，不属于本 ADR 的决策范围**：按 `ADR-052:21` 归档分支收口 A6；不改 `SQLAlchemyBacktestRepository` 映射、不改 domain、不改 DDL、零源码改动；`AC-A4` 已 `ZERO_REGRESSION`。

| # | 候选 | 内容 | 代价 / 与验收关系 |
| --- | --- | --- | --- |
| **D1（推荐）** | **单一写者 + 只读适配层** | 把 `/api/backtest/*` 写路径收敛到现有 `save_history()`；DDD 仓储退化为 `backtest_history` 的只读适配器；按「双写对拍 → 切读 → 停旧写 → 删旧路径」逐步执行，每步独立可回滚 | 是 `ADR-052` Decision 3「停旧写」的正解；需治理 6 端点 + 13 处 handler、两套 Session、500 条修剪，并补新契约测试。属独立项目（V0.4），不是 A6 的一行改动 |
| D2 | **纯加法补列硬做** | 给 `backtest_history` 补 8 列，重写 43 处断言，出数值口径对拍说明 | 与 `AC-A4`「零新增红」、`ADR-052:23`「禁止顺便改口径」、`:39`「纯加法/不改列语义」冲突，须 owner **显式放宽验收**；不推荐 |
| D3（**已执行**） | **最小止血（可作为 D1 的前置）** | 先用写门禁 / 显式 deprecation 阻止六端点再写入 `quant_backtests`，防止新夹具再生；数据模型不动 | 零 DDL、风险最低，但只解决「新夹具」，不解决「单一写者」；可作为 D1 第 0 步。2026-11-11 已按 owner 授权落地，见「执行结果」 |

**D3 的先行执行不改变本 ADR 设计决策的 `Proposed` 状态**：D1 / D2 在批准前仍不产生任何代码、DDL 或 domain 变更。将来批准范围须写明：是否允许调整 domain 实体、是否允许放宽 `AC-A4` 的断言基线、是否允许出数值口径对拍说明。

## D1 / D2 评审材料（2026-11-11 补，供 owner 裁决）

> 本节是**评审输入**，不是裁决结论。Status 仍为 `Proposed`；下列方案、步骤与判据在 owner 批准前**一律不产生代码 / DDL / domain 变更**。

### 一、三方案对照（基于 Context §5 的实测口径，非估计值）

| 维度 | D1 单一写者 + 只读适配层 | D2 纯加法补列硬做 | D3 最小止血（**已执行**） |
| --- | --- | --- | --- |
| 触及 domain 模型 | 否（仓储只读化，不改 `entities.py` 字段） | **是**（`status` / `initial_capital` 等 9 列需在 domain 侧有对应或显式豁免） | 否 |
| 新增 DDL | 否 | **是**（`backtest_history` 补 9 列） | 否 |
| 重写 legacy 断言 | 否（43 处断言指向 DDD 表，切读后需**新增**读侧断言而非重写） | **是**（43 处全量重写） | 否 |
| `AC-A4` 基线 | 不放宽（新增红 = 0 可达成） | **须显式放宽** | 不放宽 |
| 数值口径 | 不变（快照存小数绝对值，本就与 `backtest_history` 一致） | **须出对拍说明**（`entities.py` 的 `/100` 归一 vs 快照小数） | 不变 |
| 治理面（实测） | 9 个 `handle_*` + 6 端点 + 3 个后端调用文件 + 2 处前端读调用 | 同左 + 43 处断言 | 4 个写端点首条语句 |
| 处置 `D-A6-01`（读源不一致） | **是**（切读步解决） | 否（只补列，两表仍并行） | 否 |
| 遗留风险 | 读侧字段映射缺口（`status` 无对应列）+ 修剪策略差异 | 9 列语义永久分叉；两表仍双真相源 | 门禁可被移除 → 夹具再生 |

**评审结论**：Context §5 的实测把 D2 的评价进一步降低——D2 补 9 列后 `backtest_history` 同时具备「结果快照」与「任务生命周期」两套语义，正是 Context §2 阻塞点 #1/#2 的成因固化；而 D2 **不解决** `D-A6-01`，双真相源反而因列增加而更稳固。**故维持 ADR 原推荐序：D1 > D3（已执行） > D2（不推荐）**。

### 二、D1 四步工作分解（每步独立可回滚，沿用七步对拍协议）

| 步 | 动作 | 前置 | 验收判据 | 回滚物 |
| --- | --- | --- | --- | --- |
| **Step 0** | 写门禁止血 | — | 4 写端点 410 / 6 路由保留 / GET 不受影响 | **已执行**（D3，9 条契约锁） |
| **Step 1** | 双写对拍：DDD 写路径与 `save_history()` 并行写同一业务事实，比对字段与数值 | owner 批准 D1；两表主键映射方案定稿（VARCHAR 快照 ID vs INTEGER 自增） | 对拍报告逐字段一致；差异项全部有裁决 | 整库快照 + 逐条回滚 SQL + 副本演练 |
| **Step 2** | 切读：前端 2 处 DDD 读调用（仪表盘）改读 `backtest_history` 出口；后端 DDD 仓储退化为只读适配器 | Step 1 对拍通过；`status` 字段映射方案定稿（见风险 R-01） | 仪表盘读数 = 真实 `backtest_history` 行数；`AC-A4` 新增红 = 0；读能力不劣于切读前（`alpha`/`beta`/`calmar` 为增强项） | 同上；前端改动单 commit 可回退 |
| **Step 3** | 停旧写 → 删旧路径：移除 DDD 写实现与已冗余路由 | Step 2 稳定运行一个观测窗口 | 按「出口全量清点」清零：后端 controller + service、前端 API / composable / 组件、router 注册、README / PRD | 整库快照 + 路由清单回滚 |

**跨步硬约束**：Step 1 与 Step 2 之间必须留**独立观测窗口**（长度由 owner 定），窗口内 D3 门禁**保持有效**，不得为图省事提前移除——移除即 `D-A6-01` 的同类夹具再生。

### 三、D1 的可执行前置（本批已把工程能力备齐，批准即可开工）

| 前置 | 状态 | 说明 |
| --- | --- | --- |
| 写侧止血 | ✅ 已具备 | D3 端点级 410，9 条契约锁 |
| 备份 / 回滚机制 | ✅ 已具备 | 七步对拍协议已在 A6① 与 1248 行清理两处实证复用（`QBC_STEP1_PASS 12/12`） |
| 观测手段 | ✅ 已具备 | `backend/scripts/collect_quant_metrics.py` + `backend/scripts/health_probe.py`（M-01/M-02/M-03 采集通道已打通） |
| 读源真值确认 | ✅ 已具备 | Context §5.2 生产库只读实测：真实回测在 `backtest_history`（1 行） |
| **`status` 映射方案** | ❌ **未决** | 需 owner 裁决：快照无状态列，是补列（触发 DDL）、由 `note`/`summary_json` 推导、还是接受读侧无状态并在 UI 标注降级 |
| **主键映射方案** | ❌ **未决** | 需 owner 裁决：Step 1 双写时 DDD 侧 INTEGER ID 与快照 VARCHAR ID 如何一一对应 |
| **修剪策略** | ❌ **未决** | 需 owner 裁决：`save_history()` 保留 500 条（`backend/src/db/backtest_history.py`），DDD 侧无修剪；切读后历史窗口被截断到 500 条，行为变化须显式确认 |

### 四、D2 的可执行前置与代价（若 owner 仍选择 D2）

D2 需要 owner **显式书面放宽**以下四项，缺一不可启动：`AC-A4` 断言基线、`ADR-052:23` 数值口径禁令、`ADR-052:39`「纯加法 / 不改列语义」、以及「不改 domain 模型」。代价量化：新增 9 列 DDL + 43 处 legacy 断言重写 + 数值口径对拍说明 + 两表语义永久分叉，且**不解决** `D-A6-01`。**本 ADR 不推荐 D2。**

### 五、不作为选项的对照（供反证）

「什么都不做」不是选项：`D-A6-01` 会持续让仪表盘显示错误的回测数（当前恒 0，库内实有 1 条真实回测），且 D3 门禁一旦被移除，夹具行立即再生。维持现状的成本是**已知错误 + 已知复发路径**，而非零成本。

## 验收口径（沿用，不得放宽而不留痕）

1. `AC-A4`：backtest app 契约测试 nodeid 级对照**新增红 = 0**。
2. 数值口径零变化；确需变化时先出双写对拍说明（`ADR-052:23`）。
3. 每步独立可回滚 + 备份先行（整库快照 + 回滚 SQL + 回滚演练），沿用七步对拍协议（`ADR-052:22`）。
4. 下线能力按出口全量清点：后端 controller + service、前端 API / composable / 组件、router 注册、README / PRD。
5. 门禁全链：四道规则门禁 + 全量 ruff + `vue-tsc` / eslint / build / chunk gate + `check-new-any --cached` + 前端门禁；全量 pytest 与**串行**全量 vitest 零回归。

## Consequences

- **正面**：若批准 D1，则真正落地 `ADR-052` Decision 3 的单一写者，解锁 Q2-4 读模型试点与 backtest 瘦身；六端点写门禁可立即杜绝新夹具。
- **负面**：D1 触及在用的回测写路径与 domain 契约；D2 会引入列语义变化与断言重写；两者都需要独立排期，不能塞进 A6 闸门后顺手做。
- **缓解**：D3 已先行止血（4 写端点 410）；每步可回滚 + 备份先行 + 行为锁；本 ADR 的设计决策保持 `Proposed` 直到 D1/D2 评审完成。
- **不做（仍然有效）**：不借收敛重命名表 / 改 API 前缀；不改 `backtest_history` 既有列语义；不改 domain 模型；不重写 43 处 legacy 断言；不改数值口径。
- **已单独授权执行、不计入 D1 范围**：`quant_backtest_comparisons` 1248 行夹具清理（七步协议）与 `data/db_catalog.json` 重扫刷新（owner「把剩余未做完的全部完成」授权，2026-11-11）。两者是 A6 遗留的**数据卫生**，不是架构收敛。

## 待决问题（2026-11-11 逐条裁决）

> 裁决分两类：**「已裁决 / 已执行」**＝本批在 owner 授权下完成的止血与数据卫生；**「仍待 D1 评审」**＝触及 domain / 验收基线 / 数值口径的设计决策，本批不越权。

| # | 待决问题 | 依据 | 2026-11-11 裁决 |
| --- | --- | --- | --- |
| 1 | D1 / D2 / D3 选哪个，D3 是否作为 D1 第 0 步 | 本 ADR Decision 表 | **部分裁决**：D3 先行执行（作为 D1 第 0 步）；**D1 / D2 仍待评审**，不在本批拍板 |
| 2 | 6 个阻塞点逐项处置 | Context §2 | **仍待 D1 评审**：证伪结论不变，本批未改任何一处 |
| 3 | domain 模型是否允许调整 | `ADR-052:21`、`:39` | **仍待 D1 评审**：本批零 domain 改动，「domain 不变」约束未被放宽 |
| 4 | `AC-A4`「零新增红」与重写断言如何共存 | 计划书 `AC-A4` | **仍待 D1 评审**：基线未放宽；本批新增 9 条契约锁，nodeid 对照见收口报告 |
| 5 | 数值口径两套解释是否出对拍说明 | `ADR-052:23` | **仍待 D1 评审**：本批只做 4 处 `formatPercent` 量纲**注释裁决**，未改数值口径 |
| 6 | 六端点 + 13 处 handler 的治理顺序与「停旧写」判据 | `ADR-052:22` | **已裁决（止血层）**：采用端点级 410 门禁，4 个写 handler 首条语句拦截；6 条路由与 2 个 GET 保留，避免破坏 `MIN_ROUTES=41` 契约。**不等于** D1 的「下线六端点」，顺序与删除仍待 D1 |
| 7 | `save_history()` 500 条修剪 + 两套 Session 归并 | Context §2 #6 | **仍待 D1 评审**：探针 / 运行时证伪结论保留，本批未动 |
| 8 | 每步回滚物如何复用 A6 既有机制 | `ADR-052:22`、A6 ① | **已裁决并复用**：1248 行清理沿用整库 `sqlite3.backup()` 快照 + 逐行回滚 SQL + 副本回滚演练 + 单事务逐条预检/回查，`QBC_STEP1_PASS 12/12` |
| 9 | `quant_backtest_comparisons` 1248 行与 `db_catalog.json` 归属 | Context §4 | **已裁决：不并入本 ADR 的设计范围**，作为 A6 遗留数据卫生单独执行（1248→0；catalog 重扫刷新）。理由：二者不改变仓储映射 / 写者模型，纳入只会扩大 D1 评审面 |
| 10 | 与 V0.4 / `QUANT-EVOLUTION.md` Q2-1 的排期挂载 | 计划书、Q2-1 | **已裁决**：D1 完整单一写者收敛继续挂 V0.4 / Q2-1；本批成果（D3 + 数据卫生）记 V0.3 收口，不提前宣告 Q2-1 完成 |
| 11 | 归档分支落地后如何防止新夹具再生 | Context §4 | **已裁决（止血层）**：4 写端点 410 + `test-user-123` 夹具清零；但 `/api/backtest/*` 路由仍在，若未来去掉门禁仍可写，最终下线归 D1 |
| 12 | 新契约测试范围与「完成」定义 | `AC-A4` | **部分裁决**：本批新增 `test_ddd_write_guard.py` 9 条，锁定「门禁存在 / GET 不受影响 / 6 路由保留 / 不挂 router dependencies」；D1 的读侧 / 写侧 / 双轨对拍范围仍待评审 |

## 风险登记（2026-11-11 · D1 评审用）

> 风险等级 = 触发概率 × 影响面。**R-01 ~ R-03 为 D1 批准后的阻塞项**（未裁决则 Step 1/2 不得开工）；R-04 ~ R-07 为执行期管控项；R-08 为长期遗留。责任方一律为 owner（设计裁决）与执行者（实现）分列。

| # | 风险 | 触发条件 | 影响 | 缓解 / 管控 | 判据 | 责任 |
| --- | --- | --- | --- | --- | --- | --- |
| **R-01** | **`status` 字段无映射目标**：`backtest_history` 是结果快照、无状态机列（Context §5.3 实测），仪表盘「最近回测」的 `item.status === 'completed'` 分支依赖 DDD 侧独有列 | D1 Step 2 切读 | 切读后回测状态恒 `unknown` / `warning`，UI 语义降级 | owner 先裁决三选一：① 补列（触发 DDL）② 由 `note`/`summary_json` 推导 ③ 读侧显式标注降级 | 切读前后状态字段行为对照表 + UI 截图；**未裁决不得进入 Step 2** | owner 裁决 / 执行者实现 |
| **R-02** | **主键模型冲突**：DDD 侧 `id` 为 INTEGER 自增，快照侧 `id` 为 VARCHAR（实测唯一类型差异列） | D1 Step 1 双写 | 双写无法一一对应；对拍报告出现无法配对的行 | Step 1 前定稿主键映射方案；双写期间快照 ID 由业务键派生并写入 `note` 或独立映射表 | 对拍报告 100% 行可配对；不可配对行数 = 0 | owner 裁决 / 执行者实现 |
| **R-03** | **修剪策略差异**：`save_history()` 硬编码保留 500 条（`backend/src/db/backtest_history.py`），DDD 侧无修剪 | D1 Step 2 切读 | 读源切换后可见历史窗口从「全量」截断为「最近 500 条」，属行为变化而非 bug | owner 显式确认截断可接受，或把 500 提为可配置项 | 切读后 `GET /api/backtrader/history` 与 DDD 列表在 ≤500 条区间内逐条等价 | owner 裁决 |
| **R-04** | **两套 Session 与事务边界**：DDD 仓储用注入的 `Session`（`get_db`），`save_history()` 内部自开 `SessionLocal()`，两条写路径事务互不可见 | D1 Step 1 双写 | 并发写下出现「一侧提交、另一侧不可见」的中间态；双写对拍结果不稳定 | 双写期对拍报告加时间戳与并发标注；必要时对拍窗口暂停其他写流量 | 对拍重复执行 N 次结果一致（N 由 owner 定） | 执行者 |
| **R-05** | **回归面大**：D1 触及在用的回测写路径 + 仪表盘读路径 + `performance` 页依赖 | D1 任一步 | 生产功能回退，且 `AC-A4` 断言基线可能被"顺手改宽" | 每步独立 commit + 备份先行 + 逐门禁全跑；**禁止**在同批内同时改口径与改映射 | 每步：四道规则门禁 + 全量 ruff + `vue-tsc` / eslint / build / chunk gate + 同解释器 pytest nodeid 零回归 + 串行 vitest 零回归 | 执行者 |
| **R-06** | **数值口径漂移**：`entities.py` 对 `>1` 指标按 `/100` 归一，`backtest_history` 存小数绝对值（Context §2 #5） | D1 Step 1/2 | 对拍报告出现「看似不一致实则口径不同」的字段，或反之被"修"成真不一致 | 切读前先出**双写对拍说明**（`ADR-052:23` 强制），明确哪些字段本就不可直接比 | 对拍说明先于对拍报告交付，且被 owner 签字 | 执行者 / owner 确认 |
| **R-07** | **夹具再生**：D3 门禁是可被移除的一层；一旦为 Step 3 便利提前撤除，`quant_backtests` 立即重新产生夹具行 | Step 2 之后、Step 3 之前 | 回到 V0.3 清理前的脏数据状态，且清理成本需重付七步协议 | Step 2 与 Step 3 之间必须留**独立观测窗口**（长度 owner 定），窗口内门禁**保持有效**；窗口内加「夹具特征巡检」（`user_id='test-user-123'` 等） | 观测窗口内巡检命中数 = 0，且 `quant_backtests` 行数持续为 0 | 执行者监控 / owner 定窗口 |
| **R-08** | **长期双真相源残留**：即使 D1 完成，`backtest_history`（快照）与 `quant_backtests`（任务）仍是两个模型，仅写者收敛 | D1 全量完成后 | 后续开发仍可能误用 `quant_backtests` 复活第二写路径 | Step 3 的「出口全量清点」必须把表本身纳入清点范围；若保留空表，须在表注释 / README 写明「禁写」并由 `db_layout_check` 纳入 | Step 3 出口清点报告含「表级」条目；全仓无指向该表的写路径 | 执行者 |

> **风险登记不构成设计批准**：以上缓解措施与判据在 owner 裁决 D1 之前均**不启动**；R-01 ~ R-03 的裁决结果必须写回本 ADR 的「Decision」章节并把 Status 由 `Proposed` 改为 `Accepted`（或明确 `Rejected`）后方可开工。

## 执行结果（2026-11-11 · V0.3 全量收口批次）

**授权来源**：owner「把剩余未做完的全部完成」。**状态边界**：以下均为 D3 止血与数据卫生，**不构成 D1 / D2 批准**；domain、DDL、API 前缀、数值口径、`AC-A4` 基线零改动。

1. **D3 写门禁**（`backend/src/apps/backtest/api/controllers.py`）：新增 `_reject_ddd_write()` → `HTTPException(410)`，detail 指回生产活路径 `POST /api/backtrader/run`；4 个写 handler 的 docstring 后第一条语句插入调用；2 个 GET 不受影响；`controllers.router.routes` 仍 6 条。未用 router 级 `dependencies`，避免连坐 GET 并破坏 `test_api_contract.py` 的 `MIN_ROUTES=41`。契约锁 `backend/src/apps/backtest/tests/test_ddd_write_guard.py`：`9 passed`。
2. **`/summary` / `/compare` 信封补齐**：与 `data` 同级回吐 `total` / `missing`；前端新增 `createRawApi` 旁路 `compareBacktestsRaw()`、`normalizeCompareEnvelope()` 与 `missingIds`，对比页展示最多 3 个未命中 ID。绕开 `api-base.ts:170` 会剥离同级字段的默认 `parseResponse()`，不改默认解包行为，全站 vitest 基线不变。
3. **1248 行夹具清理**：`quant_backtest_comparisons` 1248→0，保留空表 / DDL / 3 索引；`QBC_STEP1_PASS 12/12`（详见 Context §4 与证据脚本 `qbc_cleanup.py`）。`backtest_history=1`、`quant_backtests=0`、`quant_strategies=131` 与其余 63 表行数 / 行字节全部不变。
4. **`data/db_catalog.json` 重扫刷新**：40 库路径集合不变，四条 `db_layout_check` 规则全绿；`rows` 更新为 `quant_backtests=0` / `comparisons=0` / `backtest_history=1`。
5. **W2 双模式等价走查**：frontend 模式真实 Chromium 运行时确认 10 可见 / 2 隐藏、② 组 3 项、无重复分组标题；rbac 模式用 Supabase `sys_menu` 只读全表快照（55 行）做路径 / 顺序 / 隐藏态 / 组件存在性静态等价核对，**15/15 PASS**。真实登录态仍不可达，未伪造。
6. **V0.3 最小度量**：`docs/project/quant-metrics-baseline.md` 冻结 M-01~M-04 口径；`metrics.py` 新增 `quant_backtest_run_total{origin,result}`，`backtrader_router.py` 三出口埋点（失败只写 debug、不影响主流程）；`backend/scripts/measure_quant_baseline.py` 只读 + 副本 + 真打 ASGI 生成机器看板。M-01/M-03 `N/A`、M-02 有本地探测读数（`scope=local_probe_only`，**不等同生产流量 P95**；本地探测逐次波动，数值以机器生成看板为准）、M-04 `0`（真实计数）。**未把 🟡 改 🟢**。
7. **未做（明确边界）**：D1 单一写者 / 只读适配层、D2 补列硬做、domain 模型调整、`ADR-052` Decision 3 的完整「停旧写 → 删旧路径」、43 处断言重写、数值口径变更 —— 全部留 V0.4 / Q2-1。

> **证据说明**：A6 证伪与清理证据在本机桌面 `ART-backups-2026-11-09\a6-cleanup\`（不入库）；本批证据在 `ART-backups-2026-11-11\v03-full-closeout\`（写前 29 原件 / 整库快照 / junit 基线 / `qbc-cleanup\db\rollback-QBC-fixtures.sql` / `w2-equivalence.json` / `quant-baseline.json`），均不入库。关键数字与运行时错误已直接写入本 ADR，避免依赖不入库路径。全过程未伪造登录态、未手写任何指标。

> 关联：`ADR-052`（回测结果单一事实源，2026-11-10 已追加「执行结果（归档分支收口）」章节）、`ADR-005` / `ADR-028`（双轨纪律）、`ADR-042`（降级必须可见）、`ADR-054`（前端分层）、`docs/NEXT.md`、`docs/QUANT-EVOLUTION.md` Q2-1。

## 执行结果（2026-12-31 · D1 Step 2「切读」已落地，owner 批准）

> owner 于 2026-12-31 批准 D1（并批准三个映射决策的默认方案）。本批完成 **Step 2（切读）**，Step 3/4 需等 **Step 2 → Step 3 之间的独立观测窗口（3 天，owner 默认值）** 到期后才能执行。D3（Step 0）已于 2026-11-11 落地（4 写端点 410）。

### 两表现状对拍（2026-12-31 实测，只读）

| 表 | 语义 | 行数 | 列数 |
| --- | --- | --- | --- |
| `quant_backtests`（DDD 轨） | 回测**任务生命周期** | **0**（A6 已清成归档空表） | 22 |
| `backtest_history`（结果快照） | 回测**结果快照**（生产活路径落点） | **2**（真实回测） | 29 |

- 仅 DDD 轨有：`commission / final_value / initial_capital / max_drawdown_duration / name / result_json / status / total_trades / updated_at`
- 仅快照有：`alpha / asset_type / benchmark_* / beta / calmar_ratio / note / relative_return / returns_json / stock_code / stock_name / strategy_name / strategy_type / summary_json / timestamps_json / volatility`
- 共有 13 列 → 与本 ADR §5.3 的实测一致；`status` 仍只存在于 DDD 侧。
- 证据：桌面 `ART-backups-2026-12-30-phase0/d1-dual-track-parity-2026-12-31.json`

### 三个映射决策的落地（owner 批准）

| 编号 | 决策 | 本批落地 |
| --- | --- | --- |
| R-01 `status` 无映射目标 | **读侧显式标注降级** | 快照行 = 已完成回测的结果 → 映射为 `BacktestStatus.COMPLETED`；按 PENDING/RUNNING 过滤返回**空**（不伪造在途任务） |
| R-02 主键模型冲突 | **业务键派生** | 读侧按 `created_at` 升序给每行分配稳定 int id（1..N）；新行只追加到末尾 → 既有序号稳定 |
| R-03 修剪策略差异 | **500 条提为可配置项** | `backtest_history.save_history` 的保留条数改为 `ART_BACKTEST_HISTORY_KEEP` 覆盖（默认 500，行为不变） |

### 实施内容

1. 新增 `backend/src/apps/backtest/infrastructure/history_read_repository.py` —— `HistoryBacktestReadRepository`（只读适配器）+ `record_to_entity()` 映射。写方法 `save / delete / update_status` 一律抛 `NotImplementedError`（写路径已由 D3 封 410，避免「两处真相源」复活）。
2. `application/dependencies.py` 的 `get_backtest_query_handler` 改为注入该只读适配器→ **读源唯一 = `backtest_history`**；写侧仍用 `SQLAlchemyBacktestRepository`（端点 410）。
3. 新增契约锁 `backend/src/apps/backtest/tests/test_history_read_repository.py` （11 例：读源、序号稳定、status 语义、过滤降级、写封锁、R-03 可配置、映射边界）。

### 实测验证

- 端点级：`GET /api/backtest/` → 200，`total=2`，返回真实回测（`name=双均线交叉策略`、 `status=completed`、`total_return=-0.0576` 快照口径）；`GET /api/backtest/1` → 200； `POST /api/backtest/` → **410**（D3 门禁未被削弱）。
- → **缺陷 D-A6-01（仪表盘「回测总数 / 最近回测」恒 0 / 恒空）已修复**。
- 既有写门禁契约锁 `test_ddd_write_guard.py` 9 例仍全绿。

### 已知降级（切读的代价，必须显式记账）

1. **`strategy_id` 过滤失效**：快照 `strategy_id` 是策略编码字符串（如 `002_dual_ma`），DDD 侧是 DB 自增 int → 不可比 → 传入的 int 过滤条件被忽略（返回全部，而非返回空造成「没有数据」假象）。若前端要恢复按策略筛选，需引入「策略编码 ↔ int id」映射表。
2. **`strategy_id` 映射为 0**（与既有 `_to_entity` 口径一致：非数字策略 ID 归 0）。
3. **数值口径直用快照**：快照存小数绝对值（`total_return=-0.0576`），与 DDD `entities` 对 `>1` 指标按 `/100` 归一的口径不同（R-06）→ 本适配器**不做换算**，与 performance 页及生产活路径一致。
4. **`initial_capital` / `final_value` 由 `equityCurve` 首/末值派生**；`max_drawdown_duration` 无来源 → 0；`commission` 沿用领域默认值。
5. **删除会让序号前移**：int id 是位置序号（非持久化主键），删行后其后行的 id 会变。若需稳定主键，应落一张 `snapshot_id ↔ int_id` 映射表（属后续版本，不在本批）。

### 未完成（按依赖顺序）

- **Step 3（停旧写）**：DDD 写端点已被 D3 封 410 → 本步实为「清理残留写代码」（`SQLAlchemyBacktestRepository` 的 save/delete/update_status 与 D3 门禁注释的清理），等 Step 2 观测窗口（3 天）到期后执行。
- **Step 4（删旧路径 / 出口清点）**：删 DDD 写路径代码、`quant_backtests` 表级「禁写」注释、 `db_layout_check` 纳入该表、README/PRD 同步。
- **跨 app 契约测试试点**（ADR-049）：与本步同批推进，目标 app = `market_insight`。

### Step 3/4 执行结果（2026-12-31）

> **窗口说明**：ADR 原要求 Step 2 → Step 3 之间留独立观测窗口（3 天，owner 定）。owner 于 2026-12-31 指示「都处理完」→ **窗口未满即提前执行**。补偿措施：① Step 2 已有端点级证据（`GET /api/backtest/` 返回 2 条真实回测、total=2）；② 写路径物理封死 + 禁写表零行门禁（夹具再生会被立刻发现）；③ 若切读侧出现异常，回退只需把 `get_backtest_query_handler` 的注入换回 `SQLAlchemyBacktestRepository`（一行）。

**Step 3 · 停旧写（物理封死，而非仅靠门禁）**

- `SQLAlchemyBacktestRepository.save / delete / update_status` 全部改为抛 `NotImplementedError`（旧实现保留为 `_*_legacy` 供 diff 追溯）→ **即便有人绕过 D3 的 410 门禁直接调仓储，也写不进第二处真相源**（R-08 根治点）。
- 既有 6 个覆盖 ORM 写路径的用例改为断言「写路径已死 + 完全未触碰数据库」。
- `db_layout_check.py` 新增**第 5 条规则「禁写表保持 0 行」**：`quant_backtests` 出现行即判定夹具再生 → 阻断（`FORBIDDEN_WRITE_TABLES` 清单，当前 1 库 1 表）。

**Step 4 · 出口全量清点（120 处引用）**

| 面 | 引用数 | 处置 |
| --- | --- | --- |
| 生产代码 | 48 | 全部为注释/ORM 模型/迁移定义；**无任何生产写路径**（写方法已封死） |
| 迁移 | 11 | 表定义 + 6 个索引 + 2 个外键（`quant_backtest_comparisons` 等引用它）→ **表保留** |
| 脚本 | 30 | `audit_backtest_dual_track.py` 是**双轨对拍工具** → 保留；其余为注释/清理脚本 |
| 测试 | 4 | 契约锁与注释 → 保留（锁「禁写」这一事实） |

**明确不做的事（避免制造新的债）**

- **不删表、不删 ORM 模型**：迁移里有外键与 6 个索引，ADR-052 要求保留空表；删表会让「外键指向不存在的表」这种问题在全新部署上炸开。
- **不删迁移 SQL 里的建表语句**：迁移是**逐字捕获实库**的真源，改它会让 `migrations/runner.py` 的 checksum 机制把「内容变了」当狼来了。
- **不删 D3 的 410 门禁与 6 条路由**：它们是既有 REST 契约的一部分（前端可能仍在调），Step 4 的验收标准是「全仓无指向该表的**写路径**」，已达成（写方法物理封死）。
- **不删 `audit_backtest_dual_track.py`**：它是本 ADR 的对拍工具，删了就没法再验证双轨。

**验收**：出口清点证据 `d1-step34-exit-audit-2026-12-31.json`（桌面批次目录）； `db_layout_check` 第 5 条实测 ✅；全量回归 nodeid 对照见 `docs/NEXT.md`。
