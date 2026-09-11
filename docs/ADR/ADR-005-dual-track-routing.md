# ADR-005: Legacy + DDD 双轨制路由

| 字段         | 值                                         |
| ------------ | ------------------------------------------ |
| **Status**   | Accepted (updated 2026-05-31: prefix 统一) |
| **Date**     | 2026-05-20                                 |
| **Deciders** | GStack Team                                |
| **Tags**     | architecture, routing, legacy, ddd         |

## Context

在引入 DDD 模块化架构（Phase 2）时，系统已有大量 Legacy 路由代码：

- `backend/routers/` 下有 quant/market/beef_cattle/sktime/performance 等多套路由
- Legacy 路由覆盖约 80+ 端点，包括 Backtrader 回测（核心业务）、Beef 爬虫（59 端点）、Sktime 时序（21 端点）
- 一次性全量迁移到 DDD 风险极高：业务不可中断，且回测/爬虫逻辑与 Legacy 框架深度耦合
- 团队资源有限，无法并行维护两套独立系统

### 考虑的方案

| 方案 | 优势 | 劣势 |
| --- | --- | --- |
| **全量迁移 DDD** | 架构统一，无技术债 | 风险极高，回测核心业务不能中断；迁移周期长，阻塞新功能 |
| **保持 Legacy** | 零迁移成本 | 业务逻辑继续分散在路由层，无法享受 DDD 的边界内聚 |
| **双轨制** | 渐进式迁移，核心业务不中断 | 两套路由并存增加认知负担，需明确哪些保留哪些迁移 |

## Decision

采用 **Legacy + DDD 双轨制路由**，明确划分两套路由的边界和生命周期。

核心原则：

1. **Legacy 路由永久保留**：Beef（59 端点）、Sktime（21 端点）为业务核心且与 Legacy 框架深度耦合，**不迁移 DDD**，永久保留在 `backend/routers/`
2. **新功能用 DDD**：所有新增业务域（14 个 DDD 模块）统一使用 `backend/src/apps/` 的四层结构
3. **共享基础设施**：两套路由共享 `router_registry` 注册、JWT 认证中间件、CacheManager、Prometheus 指标
4. **渐进式迁移**：部分 Legacy 模块（如策略管理、模拟交易）可按需迁移到 DDD，但不在当前规划内强制迁移

路由归属规则：

| 路由轨道 | 目录 | 域 | 架构模式 |
| --- | --- | --- | --- |
| **Legacy** | `backend/routers/` | Backtrader / Performance / Sktime / Beef | 薄路由 + Service 层 |
| **DDD** | `backend/src/apps/` | 14 个域（backtest/strategies/trading/iam/...） | 四层 DDD |

## Consequences

### 正面

- 零业务中断风险，回测/爬虫核心功能稳定运行
- 新功能享受 DDD 的边界内聚、CQRS、架构检查
- `router_registry` 统一注册，前端无感知路由归属
- 降低团队认知负担：明确哪些模块需要 DDD 纪律，哪些可以快速迭代

### 负面

- **两套架构并存** — 新成员需要理解两套代码组织方式
- **迁移半途风险** — 如果长期不收敛，双轨制可能变成"永久双轨"，技术债持续累积
- **测试策略分裂** — Legacy 路由用传统集成测试，DDD 模块用 CQRS 单元测试

### 缓解措施

- 在 `ARCHITECTURE_CHECK_GUIDE.md` 明确标注 Legacy 永久保留域，避免误迁移
- Legacy 路由代码标记 `# legacy: permanent` 注释，IDE 可搜索定位
- 定期（每季度）评估 Legacy 模块是否值得迁移到 DDD

## Supplements

### 2026-05-31: DDD 模块 prefix 统一为 /api/v1/<domain>

**背景**：crawler/scheduler/code-gen 三个 DDD 模块使用 `/api/<domain>` 前缀（无 /v1），其余 DDD 模块使用 `/api/v1/<domain>`。不一致导致 Vite proxy 需要为每个非标模块添加独立透传规则。

**决策**：所有 DDD 模块统一使用 `/api/v1/<domain>` 前缀。理由：

1. `/api/v1` 透传规则自动覆盖所有标准模块，新增模块无需改 vite.config.ts
2. 前端 API 路径与后端路由路径完全一致，降低调试成本
3. Legacy 路由不受影响，继续使用各自的路径前缀

**影响范围**：

- 后端：3 个 controller 的 `APIRouter(prefix=...)` 更新
- 前端：4 个 API 文件的 base path 更新
- Vite proxy：移除 3 条冗余透传规则（11→8 条），`/api/v1` 规则增加 `ws: true`

### 2026-09-11: Legacy 域清单与计数修正（ADR-028）

**背景**：本 ADR 原 §Decision 仅枚举 4 个 Legacy 域（Backtrader/Performance/Sktime/Beef），但 `router_registry._LEGACY_ROUTER_MODULES` 实际注册 **8 个**；且端点计数（Beef 59/Sktime 21、"87 条路由"）与代码实测不符。`# legacy: permanent` 标记也从未落地。

**决策**（详见 ADR-028）：

- Legacy 域权威清单 = 8 个：`quant`(247) / `market`(158) / `beef`(145) / `system`(145) / `sktime`(55) / `monitoring`(28) / `performance`(19) / `gateway`(17)，合计 **814** 端点装饰器（AST 实测）。
- **永久保留（不迁移 DDD）**：`beef`、`sktime`——已在对应路由文件加 `# legacy: permanent` 标记。
- **冻结·按需迁移（strangler-fig）**：`market`/`monitoring`/`quant`/`performance`/`system`，DDD 已有等价或更大规模域覆盖。
- `shipping_freight` 不再作为独立 Legacy 域（已并入 `crawler/cattle_global` DDD）。

**影响范围**：仅文档与注释；无路由行为变更。本 ADR 原 §Decision 的 4 域表述以 ADR-028 分类表为准。
