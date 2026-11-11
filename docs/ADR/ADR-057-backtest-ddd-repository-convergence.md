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

## Decision（候选，待 owner 裁决）

**D0 · 已批准且已执行，不属于本 ADR 的决策范围**：按 `ADR-052:21` 归档分支收口 A6；不改 `SQLAlchemyBacktestRepository` 映射、不改 domain、不改 DDL、零源码改动；`AC-A4` 已 `ZERO_REGRESSION`。

| # | 候选 | 内容 | 代价 / 与验收关系 |
| --- | --- | --- | --- |
| **D1（推荐）** | **单一写者 + 只读适配层** | 把 `/api/backtest/*` 写路径收敛到现有 `save_history()`；DDD 仓储退化为 `backtest_history` 的只读适配器；按「双写对拍 → 切读 → 停旧写 → 删旧路径」逐步执行，每步独立可回滚 | 是 `ADR-052` Decision 3「停旧写」的正解；需治理 6 端点 + 13 处 handler、两套 Session、500 条修剪，并补新契约测试。属独立项目（V0.4），不是 A6 的一行改动 |
| D2 | **纯加法补列硬做** | 给 `backtest_history` 补 8 列，重写 43 处断言，出数值口径对拍说明 | 与 `AC-A4`「零新增红」、`ADR-052:23`「禁止顺便改口径」、`:39`「纯加法/不改列语义」冲突，须 owner **显式放宽验收**；不推荐 |
| D3（**已执行**） | **最小止血（可作为 D1 的前置）** | 先用写门禁 / 显式 deprecation 阻止六端点再写入 `quant_backtests`，防止新夹具再生；数据模型不动 | 零 DDL、风险最低，但只解决「新夹具」，不解决「单一写者」；可作为 D1 第 0 步。2026-11-11 已按 owner 授权落地，见「执行结果」 |

**D3 的先行执行不改变本 ADR 设计决策的 `Proposed` 状态**：D1 / D2 在批准前仍不产生任何代码、DDL 或 domain 变更。将来批准范围须写明：是否允许调整 domain 实体、是否允许放宽 `AC-A4` 的断言基线、是否允许出数值口径对拍说明。

### 验收口径（沿用，不得放宽而不留痕）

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
