# 量化域限界上下文地图（Quant BC Map）

> 版本：v1.0 | 日期：2026-10-25 | 状态：Accepted（ADR-051）用途：量化域所有**放位决策**的裁判——新功能先归类上下文，再选宿主 app；归属争议以本图仲裁。维护纪律：跨 app 改动时同步更新本图（写入提交清单）；纳入 quarterly review。审查基线：`deliverables/gstack/quant-architecture-review-2026-10-25.md`

---

## 1. 四上下文总图

```
                        量化域（Quant Domain）
┌──────────────────────────────────────────────────────────────────────────┐
│                                                                          │
│  ┌─────────────── 研究上下文 Research ───────────────┐                    │
│  │  用户意图：把数据和想法变成"可验证的因子/策略"        │                    │
│  │  · data-center（数据源管理/质量/预览）              │                    │
│  │  · factor（因子编辑/分析/正交/稳健，前端20,020行）   │                    │
│  │  · strategy（策略CRUD/版本/模板/代码编辑）           │                    │
│  │  · market-regime（市场机制识别）                    │                    │
│  │  后端宿主：strategies app（+ factor_engine 内核）    │                    │
│  └───────────────────────┬──────────────────────────┘                        │
│                          │ 因子/策略定义（经 api/ 公共面）                   │
│                          ▼                                                   │
│  ┌─────────────── 验证上下文 Validation ─────────────┐                        │
│  │  用户意图：证明"这个策略在过去赚钱/未来可能赚钱"      │                    │
│  │  · backtest-hub（回测/优化/批量/前进检验）          │                    │
│  │  · workflow（可视化编排：30 节点 = 可组合研究管道）   │                    │
│  │  · experiment（批量实验管道）                       │                    │
│  │  · performance（绩效/归因/报告/盈亏平衡）           │                    │
│  │  后端宿主：backtest app（execution/experiment/      │                    │
│  │    analytics 三子域）+ performance app（实体化）     │                    │
│  │    + workflow app（engine 模式）                    │                    │
│  └───────────────────────┬──────────────────────────┘                        │
│                          │ 验证通过的策略                                    │
│                          ▼                                                   │
│  ┌─────────────── 执行上下文 Execution ──────────────┐                        │
│  │  用户意图：让策略在真金白银（或模拟盘）上跑起来       │                    │
│  │  · trading（模拟/实盘/风控三 Tab 合一）             │                    │
│  │  · monitor（告警/通知/熔断）                        │                    │
│  │  后端宿主：trading app                              │                    │
│  └──────────────────────────────────────────────────┘                        │
│                                                                          │
│  ┌─────────────── 数据上下文 Data ──────────────────┐                        │
│  │  用户意图：任何地方都能拿到带降级链的行情           │                    │
│  │  后端宿主：market_data app                         │                    │
│  │  对外协议：QuotePort（待建，Q1-2）                 │                    │
│  └──────────────────────────────────────────────────┘                        │
│                                                                          │
│  横切共享内核（shared/）：                                                │
│    · shared/core/alphalens_engine（截面分析引擎）                          │
│    · shared/metrics/finance_metrics（绩效纯函数，ADR-031 产物）             │
│    · shared/ports/（QuotePort/FactorEnginePort/BacktestEnginePort，目标态） │
│    · unified.db（ORM 真相源，ADR-034）+ 41 域库                            │
└──────────────────────────────────────────────────────────────────────────┘
```

## 2. Context Mapping（上游 → 下游）

| 上游 → 下游 | 模式 | 现状问题（2026-10-25） | 目标 |
| --- | --- | --- | --- |
| Research → Validation | 共享内核（factor_engine 经 api/ 公共面） | `factor_engine_port` 是门禁变通方案（docstring 自述） | 提升为正式 Port + 契约测试（Q1-2） |
| Validation → Data | 客户/供应商（backtest 向 market_data 取数） | 直连 infrastructure（`_factor_utils.py:56`；backtest→market_data 3 处） | 经 QuotePort 注入（Q1-2） |
| Validation 内部（backtest ↔ performance） | 发布语言/委托 | performance 是空壳，三服务仍在 backtest | performance 实体化（Q1-x），backtest 不再托管绩效服务 |
| Validation ↔ Research（scoring） | 合作 | 双向 import（`strategies/api/scoring_router.py:14` → backtest.infrastructure） | ADR-052/053 落地后重新评估：下沉 shared/metrics 或明确单向 |
| Execution → Data | 客户/供应商 | 基本无交（trading 不依赖 market_data） | 保持 |
| Validation → 引擎（backtrader_engine） | anticorruption / 引擎端口 | ~30 处裸 import（全域最重边） | 收敛经 BacktestEnginePort adapter（Q1-2） |

## 3. 归属声明（app / 前端子模块 → 上下文）

| 上下文 | 后端 app | 前端子模块 |
| --- | --- | --- |
| Research 研究 | strategies（宿主；factor_engine 为**研究共享内核**，非 strategies 私有） | data-center / factor / strategy / market-regime |
| Validation 验证 | backtest（三内部子域，见 §4）/ performance（实体化中）/ workflow | backtest-hub / workflow / experiment / performance |
| Execution 执行 | trading / monitor | trading / monitor |
| Data 数据 | market_data | （data-center 消费方在研究上下文） |
| 引擎（横切） | backtrader_engine（只经 Port 暴露） | — |

## 4. backtest 内部子域划分（Q1-1 目标态，行为零变化）

```
backtest/infrastructure/
├── execution/   回测执行（backtest_execution / backtest_service / data_feed / engine_adapter）
├── experiment/  实验管道（runner / optimizers / scoring / regime / evolution）
└── analytics/   分析（comparison / regime_service / 残留指标）
内部依赖规则：execution 可被 experiment 使用；analytics 不依赖 experiment。
```

## 5. 依赖规则（architecture_gate 可表达）

```
允许：
  backtest      → backtrader_engine（经 BacktestEnginePort，import 面收敛到 adapter）
  backtest      → shared/ports（协议）
  backtest      → market_data（仅经 QuotePort 注入，禁直连 infrastructure）  [ADR-031 方案b 启动条件]
  workflow      → strategies.api（factor_engine_port 正式化）
  workflow      → shared/ports
  performance   → shared/metrics, shared/core
  strategies    → shared/ports, market_data（经 QuotePort）
禁止（新增）：
  任何 app      → 另一个 app 的 infrastructure（除存量 ALLOWLIST 64 条，只减不增）
  backtest 内部：analytics → experiment（内部规则，docstring + 测试守护）
```

## 6. 放位决策流程（以后新需求来了这样做）

1. 这个功能服务哪个用户意图？→ 归类到四个上下文之一（意图对照 §1）。
2. 宿主 app/模块是否已在归属表（§3）？是 → 放进去；否 → 归属争议以本地仲裁，仲裁结果回写本图。
3. 需要跨上下文取数/取能力？→ 只允许走 §5 允许边；需要新边 → 先改本图 + 写 ADR，再写代码。
4. 新能力是"加一个节点/加一个 Port 实现 + 注册一行"？→ 是，合格（E2 节点注册表 / E1 引擎端口化）；需要"改五个 app 的三个层"？→ 设计回退重做。

## 7. 演进状态（随 Q-Px 更新）

| 项                              | 状态                     | 期   |
| ------------------------------- | ------------------------ | ---- |
| BC 地图落盘                     | ✅ 2026-10-25            | Q-P0 |
| performance API 单点归属        | ✅ 2026-10-25（ADR-053） | Q-P0 |
| backtest 三子域重组             | ⬜ 计划                  | Q1-1 |
| shared/ports/ 三协议 + adapter  | ⬜ 计划                  | Q1-2 |
| architecture_gate 地图漂移 WARN | ⬜ 计划                  | Q1-4 |
| performance 服务实体化          | ⬜ 计划                  | Q1-x |
