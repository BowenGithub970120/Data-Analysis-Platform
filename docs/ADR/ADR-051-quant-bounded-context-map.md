# ADR-051: 量化域限界上下文地图（BC Map 作为放位裁判）

## Status

Accepted（2026-10-25，owner 批准）

> **与既有规划的关系**：本 ADR 是 2026-10-25《quant_analysis 模块架构审查与可扩展架构设计》（`deliverables/gstack/quant-architecture-review-2026-10-25.md`）四篇决策草案的第一篇，随该报告的 Q-P0~Q-P4 演进路线落地。它对应项目 ROADMAP 的 quant 域子线（Q-Px），不另起炉灶。

## Context

量化域横跨前端 19 个子模块（65,918 行）与后端 7 个 app（≈122,000 行，其中 vendored ≈60,700 行），但**没有一张限界上下文地图**：

- `strategies`（13,463 行）的公开职责是"策略 CRUD"，却同时托管 `factor_engine/`（5,519 行：公式引擎、AST 沙箱、86 算子、IC/正交/稳健性全套）——因子引擎是研究上下文的共享内核，不是策略 CRUD 的私有细节。
- `backtest`（13,496 行）一个 app 内并存 6 种业务能力：回测执行、实验管道（runner 929 行 + optimizers/scoring/regime/evolution）、pyfolio 集成、绩效服务、对比、盈亏平衡。
- `performance`（563 行）全是 DDD 骨架，docstring 自述"业务逻辑委托给 backtest，本层为过渡骨架"（ADR-032，2026-07 建）——过渡 3 个月未落地。
- 跨 app 依赖靠 `architecture_gate` 的 64 条 ALLOWLIST 兜底，只涨不跌；每个新功能都要重新论证"放哪个 app"。

后果：放位决策无法查表、依赖边只增不减、契约测试所有权与业务所有权错位。

## Decision

1. **采纳四上下文地图**：研究（Research）/ 验证（Validation）/ 执行（Execution）/ 数据（Data），底部横切共享内核。地图落盘 `docs/architecture/quant-bc-map.md`，作为后续所有放位决策的裁判：新功能先归类上下文，再选宿主 app；归属争议以地图仲裁，不再每次重新论证。
2. **app 归属声明**（本期只声明、不动物理边界）：
   - 研究上下文：`strategies`（宿主；`factor_engine` 声明为研究共享内核，非 strategies 私有）、`market-regime`、`data-center`（前端模块）
   - 验证上下文：`backtest`（瘦身为 execution/experiment/analytics 三内部子域）、`performance`（实体化）、`workflow`
   - 执行上下文：`trading`、`monitor`
   - 数据上下文：`market_data`（对外协议 QuotePort，待建）
   - 引擎：`backtrader_engine`（只经 BacktestEnginePort 暴露，Q1-2 收敛 30 处裸 import）
3. **依赖规则目标态**（architecture_gate 可表达）：允许边见地图 Context Mapping 表；禁止任何 app 引用另一 app 的 `infrastructure`（除存量 ALLOWLIST 64 条，只减不增）；`backtest` 内部 analytics 不得依赖 experiment。
4. **地图维护纪律**：跨 app 改动时同步更新地图（写入提交清单）；地图纳入 quarterly review。`architecture_gate` 增加 WARN 级地图漂移检测（不阻断）：跨上下文 import 在装配日志中标注地图路径，便于发现地图过期。
5. **app 物理边界本期不动**（可逆优先）：拆 app 是低可逆动作，放到 Q-P2 之后按数据决策；本期拿到"边界收益"的成本是写一份文档。

## Consequences

- **更易**：放位从"每次论证"变"查表"；Q-P1/Q-P2 的重组（backtest 子域化、performance 实体化）有了依据；新人 onboarding 第一份文档。
- **更难**：地图会随演进过期——需要 owner 在每次跨 app 改动时同步更新的纪律成本；WARN 级漂移检测需要 architecture_gate 增量开发（Q1-4）。
- **放弃**：本期不获得物理拆分的隔离收益（那本来就不是单人阶段的最优解）。
- **可逆性**：纯文档决策，零代码风险；将来若地图划分被证明有误，改文档即可，无数据/代码迁移成本。
