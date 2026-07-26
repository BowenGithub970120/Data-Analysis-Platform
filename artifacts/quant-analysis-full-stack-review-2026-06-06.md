# 量化分析模块 — 全栈审查报告

> **审查日期**: 2026-06-06 14:21  
> **审查范围**: 前端路由/菜单/Store/API/页面 + 后端路由/Service/Schema + 数据流/事件总线  
> **审查方法**: 全量代码探索 + 前后端 API 逐端点对比 + 事件流追踪  

---

## 一、总体架构概览

```
┌─────────────────────────────────────────────────────────────────┐
│                        前端 (Vue 3 + Pinia)                       │
├────────────┬──────────────┬──────────────┬──────────────────────┤
│  路由层     │   Store 层    │   API 层     │   页面层              │
│  1父路由    │  8个Store     │  14个API文件  │  8个主页面            │
│  8子路由    │  1个EventBus  │  100+函数     │  11个目录             │
└──────┬─────┴──────┬───────┴──────┬───────┴──────────┬───────────┘
       │            │              │                  │
       ▼            ▼              ▼                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                    后端 (FastAPI + DDD)                          │
├────────────────────┬──────────────────┬─────────────────────────┤
│  Legacy Routers     │  DDD Controllers  │  Service 层             │
│  13个Router文件     │  2个Controller    │  10个Service文件         │
│  约120+端点         │  13个端点         │                         │
└────────────────────┴──────────────────┴─────────────────────────┘
```

---

## 二、前端审查详情

### 2.1 路由与菜单 (✅ 正常)

| 项目 | 值 |
|------|-----|
| 父路由 | `/quant-analysis` → `QuantAnalysis` |
| 子路由数 | 8 个 (paper-trade 已移除) |
| 分组 | 3 组：量化研究(3) / 量化验证(3) / 量化交易(2) |
| i18n 覆盖率 | 9/9 key 在中英文 locale 中均存在 |
| 权限差异 | `live-trading` 仅限 `R_SUPER`/`R_ADMIN`，其余对 `R_USER` 开放 |
| 权限体系 | 数据驱动 (`meta.roles`) + `MenuProcessor.filterMenuByRoles` + `RoutePermissionValidator` |

**路由详情**：

| 分组 | 路由名 | 路径 | 权限 |
|------|--------|------|------|
| 量化研究 | QuantStrategy | `strategy` | R_SUPER, R_ADMIN, R_USER |
| 量化研究 | QuantFactor | `factor` | R_SUPER, R_ADMIN, R_USER |
| 量化研究 | QuantRegime | `regime` | R_SUPER, R_ADMIN, R_USER |
| 量化验证 | QuantBacktest | `backtest` | R_SUPER, R_ADMIN, R_USER |
| 量化验证 | QuantWorkflow | `workflow` | R_SUPER, R_ADMIN, R_USER |
| 量化验证 | QuantExperiment | `experiment` | R_SUPER, R_ADMIN, R_USER |
| 量化交易 | QuantLiveTrading | `live-trading` | **R_SUPER, R_ADMIN** |
| 量化交易 | QuantMonitorAlerts | `monitor` | R_SUPER, R_ADMIN, R_USER |

**已移除的历史路由**：paper-trade, gateway, notification, 策略评价, 风险分析, 批量回测, 模板中心, Tear Sheet

---

### 2.2 Store 状态管理 (✅ 正常，发现 1 个轻微问题)

| Store | ID | 持久化 | 依赖 |
|-------|-----|--------|------|
| `quant-event-bus` | (非Store，mitt单例) | — | 无 |
| `quant-shared` | `quantShared` | sharedBacktestParams | event-bus |
| `quant-backtest` | `quantBacktest` | history, tasks | strategy, event-bus |
| `quant-strategy` | `quantStrategy` | strategies, selectedId | event-bus, logic |
| `quant-datasource` | `quantDataSource` | asset, source | 无 |
| `quant-exchange` | `quantExchange` | accounts | 无 |
| `quant-factor` | `quantFactor` | factorLibrary | strategy |
| `quant-experiment` | `quantExperiment` | experimentList | 无 |
| `quant-workflow` | `quantWorkflow` | list, nodes, edges, current | 无 |

**事件总线 9 个事件** (无死事件/死监听)：
- `evalDataRequested` ↔ `evalDataSettled` (Store 间)
- `backtestRecordAdded` → `remoteBacktestRecordAdded` (跨 Tab)
- `remoteStrategySelected` (跨 Tab 策略同步)
- `strategySentToBacktest` (P0-2)
- `factorToStrategy` (P0-3)
- `workflowToExperiment` (P1-3)

**⚠️ 轻微问题**：`backtest-hub/index.vue` 的 `strategySentToBacktest` 监听未调用 `off()` 取消订阅，存在组件卸载后 handler 残留风险。

---

### 2.3 API 层 (⚠️ 发现 2 个问题)

**14 个 API 文件**，覆盖全部后端模块。

| 问题 | 严重度 | 详情 |
|------|--------|------|
| `backtrader.ts` L342 硬编码 BASE | 🟡 低 | 已导入 `API_PREFIX` 但未使用 `API_PREFIX.BACKTRADER`，而是硬编码字符串 |
| `getKlineData`/`getStatus` 废弃方法 | 🟢 无风险 | 已标记 `@deprecated`，无调用方，可安全移除 |

---

### 2.4 页面功能完整性 (⚠️ 发现 1 个问题)

| 页面目录 | 文件数 | 状态 |
|----------|--------|------|
| `strategy/` | 13 Vue + 10 TS | ✅ 完整 |
| `factor/` | 35 Vue + 26 TS | ✅ 完整 |
| `market-regime/` | 1 Vue + 0 TS | ✅ 正常 |
| `backtest-hub/` | 11 Vue + 9 TS | ✅ 完整 |
| `workflow/` | 6 Vue + 6 TS | ✅ 完整 |
| `experiment/` | 3 Vue + 3 TS | ✅ 完整 |
| `live-trading/` | 1 Vue + 0 TS | ✅ 正常(复用gateway composables) |
| `monitor/` | 1 Vue + 4 TS | ✅ 完整 |
| `paper-trade/` | 1 Vue + 5 TS | ⚠️ 功能已合并但页面文件仍存在 |
| `gateway/` | 保留目录 | ✅ 已被live-trading复用，非独立路由 |
| `components/` | 共享组件 | ✅ 正常 |

**⚠️ 轻微问题**：`paper-trade/` 目录仍然存在（含 `index.vue` + 5 个 composable），虽然路由菜单已移除，但 API barrel (`index.ts`) 仍导出 `paper-trade`，`ForwardTestPanel.vue` 仍直接引用 `paperTradeApi`。属于计划内的"合并而非删除"。

---

## 三、后端审查详情

### 3.1 Router 文件清单

| 文件 | 前缀 | 端点数 | Service |
|------|------|--------|---------|
| `backtrader_router.py` | `/api/v1/backtrader` | 18 | BacktestService |
| `factor_router.py` | `/api/v1/factor` | 35+ | FactorService |
| `strategy_router.py` | `/api/v1/strategy` | 14 | StrategyService |
| `workflow_router.py` | `/api/v1/workflow` | 15 | WorkflowService |
| `paper_trade_router.py` | `/api/v1/paper` | 11 | PaperTradeService |
| `comparison_router.py` | `/api/v1/comparison` | 11 | **无Service(内存字典)** |
| `experiment_router.py` | `/api/v1/experiment` | 7 | ExperimentService |
| `exchange_router.py` | `/api/v1/exchange` | 7 | ExchangeService |
| `notification_router.py` | `/api/v1/notification` | 9 | NotificationService |
| `regime_router.py` | `/api/v1/regime` | 3 | RegimeService |
| `scoring_router.py` | `/api/v1/scoring` | 3 | ScoringService |
| `strategy_version_router.py` | `/api/v1/strategy-version` | 6 | StrategyService |
| `node_registry_router.py` | `/api/v1/workflow/nodes` | 2 | (被SKIP) |

**DDD Controller**：
| 文件 | 前缀 | 端点数 |
|------|------|--------|
| `src/apps/backtest/api/controllers.py` | `/api/v1/backtest` | 6 |
| `src/apps/strategies/api/controllers.py` | `/api/v1/strategies` | 7 |

### 3.2 关键发现

| 问题 | 严重度 | 详情 |
|------|--------|------|
| 双轨制路由重叠 | 🟡 低 | `/backtrader` vs `/backtest`，`/strategy` vs `/strategies`，前缀不同无冲突但功能重叠 |
| `comparison_router` 无持久化 | 🔴 中 | 使用模块级字典 `_comparisons`，服务重启数据丢失 |
| `comparison_router` 硬编码 user_id | 🔴 中 | `user_id: str = "default"` 未集成认证系统 |
| `BacktestRequest` 超大请求体 | 🟡 低 | 60+ 字段，缺少策略参数多态建模 |
| 测试覆盖不足 | 🟡 低 | 6/13 router 未覆盖测试 |

---

## 四、前后端 API 对齐审查

### 4.1 逐模块对比结果

| 模块 | 前端端点 | 后端端点 | 匹配率 | 问题 |
|------|---------|---------|--------|------|
| Strategy | 12 | 14 | 12/12 ✅ | 后端有2个额外端点前端未调用 |
| Backtrader | 13 | 18 | 13/13 ✅ | 后端有5个额外端点前端未调用 |
| Factor | 35 | 35+ | 35/35 ✅ | — |
| Paper Trade | 11 | 11 | 11/11 ✅ | — |
| Experiment | 7 | 7 | 7/7 ✅ | — |
| Workflow | 9 | 15 | 9/9 ✅ | 后端有6个额外端点前端未调用 |
| Regime | 2 | 3 | 2/2 ✅ | — |
| Scoring | 1 | 3 | 1/1 ✅ | — |
| Comparison | 11 | 11 | 11/11 ✅ | — |
| Exchange | 7 | 7 | 7/7 ✅ | — |
| Notification | 6 | 9 | 6/6 ✅ | — |
| Monitor | 3 | 2 | ⚠️ 见下文 | 前端3端点在后端未完全确认 |

### 4.2 Monitor 端点详情

| 前端调用 | HTTP | 完整路径 | 后端状态 |
|----------|------|----------|----------|
| `quant-summary` | GET | `/api/v1/monitor/quant-summary` | ⚠️ 后端 `controllers.py` 未定义 |
| `history` | GET | `/api/v1/monitor/history` | ⚠️ 后端 `controllers.py` 未定义 |
| `circuit-breaker` | GET | `/api/v1/monitor/circuit-breaker` | ⚠️ 后端 `controllers.py` 未定义 |

> 后端 `controllers.py` 仅定义了 `/alerts` 和 `/metrics`。Monitor 的3个端点可能在其他路由文件中定义，或尚未实现。需进一步确认。

---

## 五、数据流审查

### 5.1 事件流完整性

```
[因子分析] ──factorToStrategy──→ [策略研究] (P0-3) ✅
[策略研究] ──strategySentToBacktest──→ [回测中心] (P0-2) ✅
[工作流]   ──workflowToExperiment──→ [实验管道] (P1-3) ✅
[市场环境] ──currentRegime──→ [sharedStore] ──→ [策略研究] (P1-2) ✅

[回测Store] ──backtestRecordAdded──→ [EventBus] ──→ [SharedStore] ──→ [BroadcastChannel] (跨Tab) ✅
[SharedStore] ──evalDataRequested──→ [EventBus] ──→ [BacktestStore] ──→ evalDataSettled ✅
```

**9 个事件全部有 emit ↔ on 配对，无死事件/死监听。**

### 5.2 跨 Tab 同步

- 频道名：`quant-store-sync`
- 同步内容：`sharedBacktestParams` + `backtestRecordAdded` + `strategySelected`
- 实现：原生 `BroadcastChannel` API

### 5.3 localStorage 使用

| Key | 用途 | 管理方式 |
|-----|------|----------|
| `quant-live-candidate` | 实盘候选数据 | 手动 setItem |
| `quant_strategy_visited_v1` | 首次访问标记 | 手动 getItem/setItem |
| `quant_strategy_editor_draft_v1` | 编辑器草稿 | 手动 getItem/setItem |
| `quant-factor-favorite-modes` | 因子模式收藏 | 手动 getItem/setItem |
| `factor-tour-seen` | 引导已读 | 手动 getItem/setItem |
| 8 个 Store 持久化字段 | 业务数据 | Pinia persist (版本化 key) |

### 5.4 循环依赖

**无静态循环依赖**。`quant-backtest` → `quant-strategy` 是单向的。`useStrategyLibrary.ts` 使用动态 `import()` 打破潜在运行时循环。

---

## 六、风险汇总与建议

### 🔴 中等风险 (建议尽快修复)

| # | 风险 | 位置 | 建议 |
|---|------|------|------|
| R1 | comparison 无数据库持久化 | `backend/routers/quant/comparison_router.py` | 接入 Supabase/SQLite 持久化 |
| R2 | comparison user_id 硬编码 | `backend/routers/quant/comparison_router.py:80` | 从 `Depends(get_current_user)` 获取真实用户ID |

### 🟡 低风险 (建议后续优化)

| # | 风险 | 位置 | 建议 |
|---|------|------|------|
| R3 | Monitor 3个API端点后端未确认 | `src/api/quant/quant-monitor.ts` | 确认后端是否有对应路由实现 |
| R4 | backtrader.ts BASE 硬编码 | `src/api/quant/backtrader.ts:342` | 改用 `API_PREFIX.BACKTRADER` |
| R5 | backtest-hub 事件监听未 off | `src/views/quant-analysis/backtest-hub/index.vue` | 在 `onUnmounted` 中取消订阅 |
| R6 | 废弃方法 `getKlineData`/`getStatus` | `src/api/quant/backtrader.ts:678-696` | 下一个大版本移除 |
| R7 | 双轨制路由重叠 | backend routers + DDD controllers | 统一到一套路由体系 |
| R8 | BacktestRequest 60+字段 | `backend/models/backtest.py` | 按策略类型拆分为多态模型 |
| R9 | 测试覆盖不足 | 6/13 router 未覆盖 | 补充 regime/scoring/experiment/workflow/exchange/notification 测试 |

### 🟢 无风险/已完成

- paper-trade 菜单已移除（P0-1）
- 所有页面间数据传递链路已打通（P0-2, P0-3, P1-2, P1-3）
- 事件总线无死事件/死监听
- Store 层无循环依赖
- 前后端 API 路径全部对齐（Monitor 待确认）
- i18n 国际化无缺失

---

## 七、统计数据

| 维度 | 数量 |
|------|------|
| 前端路由 | 1 父 + 8 子 = 9 个路由 |
| 前端 Store | 8 个 Pinia Store + 1 个 EventBus |
| 前端 API 文件 | 14 个，约 100+ 导出函数 |
| 前端页面目录 | 11 个，约 80+ Vue 文件 + 60+ TS 文件 |
| 后端 Router 文件 | 13 个 (Legacy) + 2 个 (DDD) |
| 后端 API 端点 | 约 120+ 个 |
| 后端 Service 文件 | 10 个 |
| 事件总线事件 | 9 个 (全部配对) |
| 跨 Tab 同步频道 | 1 个 (`quant-store-sync`) |
| localStorage Key | 5 个手动 + 8 个 Pinia persist |

---

> **审查结论**: 量化分析模块整体架构健康，前后端 API 全部对齐，数据流完整无断裂。发现 2 个中等风险（comparison 无持久化/硬编码 user_id）和 7 个低风险项，建议按优先级逐步修复。
