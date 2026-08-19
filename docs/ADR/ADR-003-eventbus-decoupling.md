# ADR-003: EventBus 解耦模式（mitt）

| 字段         | 值                                       |
| ------------ | ---------------------------------------- |
| **Status**   | Accepted                                 |
| **Date**     | 2026-05-18                               |
| **Deciders** | GStack Team                              |
| **Tags**     | architecture, eventbus, decoupling, mitt |

## Context

GStack 前端采用 Pinia Store 管理状态，5 个业务域的 Store 之间存在交互需求：

- **认证状态变更** → 需通知所有域清空/刷新数据（如 logout 时）
- **回测完成** → 需通知监控域记录事件、通知策略域更新因子统计
- **交易信号触发** → 需通知监控域风控检查、通知行情域订阅更新

初始实现中，Store 之间通过直接 import 调用形成依赖网：

```
backtestStore → strategiesStore → marketDataStore
     ↓              ↓
 monitorStore ← tradingStore
```

问题：

1. **紧耦合** — Store 修改导致级联变更
2. **循环依赖风险** — A→B→C→A 的循环引用导致 Vite 构建警告甚至运行时错误
3. **测试困难** — 无法独立测试单个 Store，必须 mock 整个依赖链
4. **职责模糊** — Store 既管理状态又协调其他 Store，违反单一职责

### 考虑的方案

| 方案 | 优势 | 劣势 |
| --- | --- | --- |
| **直接 import 调用** | 简单直接 | 紧耦合、循环依赖、难测试 |
| **Pinia Plugin** | 与 Pinia 集成 | 仅限 Store 生命周期钩子，不适合业务事件 |
| **mitt EventBus** | 轻量（200B）、TypeScript 支持、无依赖 | 事件流不透明、需手动管理生命周期 |
| **Vue 3 provide/inject** | 组件层解耦 | 仅适用于组件树，不适用于 Store 层 |

## Decision

采用 **mitt EventBus** 实现跨 Store 事件驱动解耦，按职责划分为 3 个总线：

### 1. authEventManager — 认证事件总线

```typescript
// 事件定义
type AuthEvents = {
  'auth:login': { user: User; session: Session }
  'auth:logout': { reason?: string }
  'auth:token-refreshed': { session: Session }
  'auth:session-expired': void
}
```

职责：认证状态变更广播，所有 Store 监听此总线以响应登录/登出

### 2. QuantEventBus — 量化业务事件总线

```typescript
// 事件定义
type QuantEvents = {
  'backtest:started': { jobId: string; strategyId: string }
  'backtest:completed': { jobId: string; result: BacktestResult }
  'backtest:failed': { jobId: string; error: Error }
  'signal:generated': { signal: TradingSignal }
  'signal:executed': { orderId: string; signalId: string }
  'market:subscription-updated': { symbols: string[] }
}
```

职责：量化核心业务流程事件，backtest/trading/market_data 域之间的核心通信

### 3. businessEventManager — 业务运营事件总线

```typescript
// 事件定义
type BusinessEvents = {
  'strategy:created': { strategyId: string }
  'strategy:updated': { strategyId: string; changes: Partial<Strategy> }
  'alert:triggered': { alert: Alert }
  'alert:acknowledged': { alertId: string }
  'data:import-completed': { source: string; records: number }
}
```

职责：运营层面的事件通知，策略管理/监控告警/数据导入等

### 设计原则

1. **类型安全** — 每个总线使用 TypeScript 泛型定义事件类型，编译时检查
2. **命名约定** — `{domain}:{action}` 格式，如 `backtest:completed`
3. **单向数据流** — 事件只携带 ID 和轻量 payload，消费者自行查询详情
4. **生命周期管理** — 组件卸载时自动 off，Store 销毁时清理监听

## Consequences

### 正面

- **松耦合** — Store 之间零直接依赖，修改一个 Store 不影响其他
- **可测试** — 每个 Store 可独立测试，通过 EventBus mock 模拟跨域交互
- **可扩展** — 新增事件监听无需修改发布方，符合开闭原则
- **轻量** — mitt 仅 200B，无运行时开销

### 负面

- **事件流不透明** — 事件的发布/订阅关系分散在各 Store 中，无法一览全貌
- **调试困难** — 事件链路不如直接调用直观，需要借助 DevTools 或日志追踪
- **生命周期风险** — 忘记 off 监听会导致内存泄漏和重复执行
- **事件风暴** — 如果不加约束，事件数量可能膨胀，需定期治理

### 缓解措施

- 在 `docs/` 维护 **EVENT_CATALOG.md** 事件目录，记录所有事件的发布方/消费方/payload
- 封装 `useEventBus` composable，自动管理 on/off 生命周期
- ESLint 规则检测 `on` 是否配对 `off`
- 事件 payload 限制为 ID + 基本类型，禁止传递复杂对象
