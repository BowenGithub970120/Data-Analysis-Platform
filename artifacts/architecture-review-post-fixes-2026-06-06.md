# 架构设计评审报告 — 多轮修复后

> **评审日期**: 2026-06-06
> **评审范围**: 全项目架构（后端 + 前端），聚焦多轮修复后的残余架构设计问题
> **评审基线**: CODE_REVIEW_REPORT_20260605（38项）+ 量化模块全栈审查（9项风险修复）+ Market Insight 审查（8项修复）+ P0-P3 全量优化（18项）

---

## 总体结论

**架构健康度：7.2 / 10**（较修复前 6.8 提升约 +0.4）

多轮修复有效消除了**功能级风险**（lifespan 注入、XSS、IP 白名单 fail-open、comparison 持久化等），项目现在可以**安全启动和运行**。但修复过程也暴露和引入了若干**架构层面的设计债**——这些问题不影响当前运行，但会在未来 3~6 个月的迭代中逐渐成为阻力。

**核心矛盾**：系统的"能力完备性"（后端 87+ 路由、33 因子端点、4 熔断器）远超"架构一致性"——双轨制、三套模型层、事件总线无治理、前端 Store 职责漂移等结构性问题，随着修复被逐层叠加而非收敛。

---

## 一、架构设计问题清单

### A1. 🔴 双轨制路由的战略模糊 — Legacy 与 DDD 功能重叠无收敛路径

**现状**：
- Legacy 路由 43 个模块（`backend/routers/`）+ DDD 路由 14 个模块（`backend/src/apps/`），共 57 个路由模块
- 两者通过 `router_registry.py` 统一注册，前缀不同，**技术上无冲突**
- 但功能存在明确重叠：

| 业务域 | Legacy 路由 | DDD 路由 | 重叠程度 |
|-------|------------|---------|---------|
| 回测 | `backtrader_router`（/api/v1/backtrader） | `backtest/controllers`（/api/v1/backtest） | 高：运行/历史/状态 |
| 策略 | `strategy_router`（/api/v1/strategy） | `strategies/controllers`（/api/v1/strategies） | 高：CRUD |
| 告警 | `alert_router`（/api/v1/alerts） | `monitor/controllers`（/api/v1/monitor） | 中：告警+指标 |
| 交易 | `gateway_router` + `exchange_router` | `trading/controllers` | 中：订单/持仓 |
| 文章 | `beef/articles` | `article/controllers` | 低：域不同 |

**风险**：
1. 前端 `API_PREFIX` 中 `STRATEGY: '/api/v1/strategy'` 指向 Legacy，但 DDD 有 `/api/v1/strategies`。新功能开发时选择哪条轨道没有明确指南
2. `router_registry.py` 的 `_SKIP_ROUTERS` 和 `_ROUTER_OVERRIDES` 已有 27 条配置，维护成本持续增长
3. 修复 R8（BacktestRequest 拆分）只改了 Legacy 层的 `backend/models/backtest.py`，DDD 层的 `backend/src/apps/backtest/` 有自己的 schema，两套模型会逐渐分叉

**建议**：
- 制定 **Route Migration ADR**：明确哪些域走 Legacy→DDD 渐进迁移，哪些域永久保留 Legacy
- 消除 "strategy vs strategies" 前缀歧义——至少一方应使用明确的版本前缀（如 `/api/v1/v2/strategies`）
- 短期：在 `API_PREFIX` 中添加注释标注每个前缀的轨道归属

---

### A2. 🔴 三套模型层并存 — ORM / Pydantic Schema / DDD Schema

**现状**：
```
┌─────────────────────────────────────────────────────┐
│ backend/db/models/    ← SQLAlchemy ORM（16 个模型）  │
│ backend/models/       ← Pydantic Schema（API DTO）   │
│ backend/src/apps/*/api/schemas.py ← DDD Schema       │
│ backend/src/apps/*/domain/entities.py ← DDD Entity   │
└─────────────────────────────────────────────────────┘
```

- 同一个业务概念（如 Backtest）在三层各有一套定义
- 修复 R8 在 `backend/models/backtest.py` 新增了 `StrategyParams` 等 11 个子模型，但 DDD 层的 `backend/src/apps/backtest/` 有独立的 schema 定义
- `backend/db/models/__init__.py` 的注释已明确区分 ORM vs Pydantic，但 DDD 层的 Entity 未被纳入文档

**风险**：
1. 字段变更时需同步修改 3 处，遗漏概率极高
2. `BacktestRequest` 拆分后，Legacy Service 的 `_collect_strategy_params()` 同时兼容新旧格式（`getattr` + `_extract_sub_params`），兼容代码将永久残留
3. ORM model 和 Pydantic schema 之间的映射是手动的（无 `from_attributes=True` 统一转换）

**建议**：
- 短期：在 `backend/db/models/__init__.py` 的架构说明中补充 DDD 层的定位
- 中期：Pydantic v2 的 `model_config = ConfigDict(from_attributes=True)` 让 API schema 直接从 ORM model 生成，消除手动映射
- 长期：DDD 层的 Entity 和 Legacy 层的 Pydantic schema 应逐步统一为一套

---

### A3. 🟡 事件总线无治理 — QuantEventBus 缺少生命周期和类型安全

**现状**：
- `quantEventBus` 基于 `mitt`，全局单例，5 个事件类型
- 修复 P0-2/P0-3/P1-3 新增了 `strategySentToBacktest`、`factorToStrategy`、`workflowToExperiment` 三个跨页面事件
- 修复 R5 在 `onBeforeUnmount` 中添加了 `off('strategySentToBacktest')`，但其他两个新事件未清理
- 事件 payload 是松散类型（`Record<string, unknown>`），无运行时校验

**风险**：
1. 事件监听泄漏：`factorToStrategy` 和 `workflowToExperiment` 的 `on()` 未在 unmount 中 `off()`
2. 事件风暴风险：`mitt.emit` 是同步广播，若某个监听器抛异常会中断后续监听器
3. 事件重放/去重：`strategySentToBacktest` 在页面跳转后 emit，但目标页面可能在 `onMounted` 之前就已 emit，事件丢失
4. 无事件日志/审计：事件流转无法追踪，调试困难

**建议**：
- 统一清理：创建 `useQuantEventBus()` composable，自动在 `onBeforeUnmount` 中 `off()` 所有已注册事件
- 事件缓冲：对页面跳转类事件增加 1~2 秒缓冲窗口，确保目标页面已挂载
- 事件日志：开发环境下记录所有 emit/on/off 调用

---

### A4. 🟡 前端 Store 职责漂移 — quant-shared 成为"万能中转站"

**现状**：
- `quant-shared.ts` 承载了：共享回测参数、评估数据、最后回测结果、投资组合持仓、市场环境状态、BroadcastChannel 同步
- 其中 `currentRegime`（市场环境）和 `portfolioPositions`（投资组合持仓）与"共享回测参数"无关
- `lastBacktestResult` 被策略页面的 "回测速览" 功能消费，但回测结果本质上是回测页面的数据
- 9 个 quant-* store 文件中，`quant-shared` 是唯一跨模块耦合点

**风险**：
1. `quant-shared` 职责不清晰，容易成为"随便往里塞数据"的垃圾桶
2. BroadcastChannel 同步逻辑嵌入 Store 内部，与状态管理混合
3. `persist.pick: ['sharedBacktestParams']` 只持久化了一个字段，其他状态在刷新后丢失

**建议**：
- 拆分 `quant-shared.ts`：
  - `quant-backtest-params.ts` → 共享回测参数 + BroadcastChannel 同步
  - `quant-regime.ts` → 市场环境状态
  - `quant-portfolio.ts` → 投资组合持仓
- BroadcastChannel 同步逻辑抽取为独立 composable `useCrossTabSync()`

---

### A5. 🟡 Service 层兼容代码永久残留 — _collect_strategy_params 的 getattr 陷阱

**现状**：
- 修复 R8 后，`backtest_service.py` 的 `_collect_strategy_params()` 同时兼容：
  - 旧版扁平字段（`getattr(request, 'fast_period', None)`）
  - 新版 `strategy_params` 子模型（`_extract_sub_params()`）
- `_extract_sub_params()` 使用 `model_dump(exclude_none=True)` 或 `__dict__` 遍历，是动态反射而非显式映射
- 50 行 `param_mappings` 列表仍然保留

**风险**：
1. 旧版扁平字段永远不会被移除（因为兼容代码存在），形成"永远的过渡态"
2. `_extract_sub_params()` 的 `sub_model_attrs` 列表与 `StrategyParams` 的实际字段不同步风险
3. 50 行 `param_mappings` 中的别名映射（如 `fast_window → fast_period`）是历史包袱，增加理解成本

**建议**：
- 设定兼容代码的过期时间（如 2026-Q3），到时移除旧版 getattr 分支
- `_extract_sub_params()` 改为显式字段映射，避免动态反射
- 短期：在 `param_mappings` 上方添加 `# TODO: 2026-Q3 移除旧版扁平字段兼容` 注释

---

### A6. 🟡 Monitor DDD 层使用内存仓储 — 生产级持久化缺失

**现状**：
- `backend/src/apps/monitor/` 的 DDD 层使用 `InMemoryAlertRepository` 和 `InMemoryMetricRepository`
- 每次 `get_repos()` 调用创建新实例，请求间无状态共享
- `quant-summary` / `circuit-breaker` / `history` 端点的实现在 controllers.py 中直接调用 `system_monitor` 和 `GatewayManager`（绕过 DDD 分层）

**风险**：
1. 告警和指标在进程重启后丢失
2. DDD 层的四层架构（controllers → command_handlers → domain → repositories）对 Monitor 域来说过重，实际只有 CRUD + 读系统状态
3. `controllers.py` 中混合了 DDD 风格（Command/Query）和 Legacy 风格（直接调用 system_monitor），不一致

**建议**：
- Monitor 域的告警持久化应复用已有的 `backend/db/models/alert.py`（AlertRule/AlertEvent ORM）
- 或者明确 Monitor DDD 层为"只读仪表盘"，告警持久化走 Legacy `alert_router`
- 短期：在 `controllers.py` 顶部注释说明混合风格的原因

---

### A7. 🟡 前端 API 层缺乏统一缓存策略

**现状**：
- `src/api/quant/backtrader.ts` 使用 `createApi(BASE)` 封装，每个函数独立 try-catch
- `src/api/quant/comparison.ts` 类似模式
- 后端有 `CacheManager`（lifespan 初始化），但前端没有对应的缓存层
- `src/utils/http/api-base.ts` 的 `parseResponse` 有逻辑缺陷（CODE_REVIEW #16，未确认是否已修复）

**风险**：
1. 相同 API 在不同页面重复请求（如策略列表在策略页/回测页/实验管道各请求一次）
2. SSE 流式数据与 REST 数据之间没有协调机制（回测运行中 SSE 推送进度，结束后再 REST 拉结果，可能数据不一致）
3. 无请求去重/防抖机制

**建议**：
- 引入前端缓存层：`useSWR` 或 Pinia 插件式缓存（基于 `CacheManager` 的 TTL 配置）
- 对高频 API（策略列表、因子列表）增加 `stale-while-revalidate` 策略
- 短期：在 `api-base.ts` 中增加请求去重（相同 URL + 参数的并发请求合并）

---

### A8. 🟡 鉴权中间件与 Depends(get_current_user) 双重校验

**现状**：
- `app_factory.py` 第 93 行注册了全局 `AuthMiddleware`（中间件层）
- 修复 R2 后 `comparison_router.py` 的每个端点又加了 `Depends(get_current_user)`（路由层）
- 其他 Legacy 路由中部分有 `Depends(get_current_user)`，部分没有

**风险**：
1. 鉴权逻辑在两个层级重复执行，增加请求延迟
2. `AuthMiddleware` 可能对某些路径放行（如 `/health`），但路由层的 `Depends(get_current_user)` 不感知中间件的放行规则
3. 不一致：有些路由靠中间件鉴权，有些靠 Depends，开发者不知道该用哪种

**建议**：
- 制定统一鉴权策略：
  - 方案A：全局 `AuthMiddleware` 做粗粒度放行/拦截，路由层 `Depends(get_current_user)` 做细粒度用户提取
  - 方案B：移除全局 `AuthMiddleware`，所有路由统一使用 `Depends(get_current_user)`
- 推荐 **方案A**（当前架构已倾向于此），但需文档化中间件的放行规则

---

### A9. 🟢 修复引入的技术债 — comparison_router 重写的质量隐患

**现状**：
- 修复 R1/R2 后 `comparison_router.py` 从内存字典重写为 SQLAlchemy ORM
- `to_dict()` 方法手动做驼峰转换（`backtest_task_ids` → `backtestTaskIds`）
- `_get_user_id(user)` 从 JWT payload 提取 `sub` 字段，但无类型定义（`user: dict`）
- `Comparison` ORM 的 `backtest_task_ids` 使用 JSON 字符串存储（`backtest_task_ids_json`），而非 PostgreSQL 的 `JSONB` 类型

**风险**：
1. JSON 字符串存储无法在 SQL 层面查询/索引 task_id
2. 手动驼峰转换容易遗漏字段（新增字段时必须记得同步 `to_dict()`）
3. `user: dict` 无类型安全，JWT payload 结构变更时无编译期检查

**建议**：
- `backtest_task_ids` 改为 `JSONB` 类型（`sqlalchemy.dialects.postgresql.JSONB`）
- 驼峰转换使用统一的序列化工具（如 Pydantic 的 `alias_generator`）
- 定义 `CurrentUser` TypedDict 替代 `dict`

---

### A10. 🟢 Alembic 迁移未覆盖新增 ORM 模型

**现状**：
- 新增了 `Comparison`、`MarketInsightAuditLog` 两个 ORM 模型
- `backend/db/models/__init__.py` 已注册
- 但 `alembic/` 目录下的迁移脚本未生成对应的 migration 文件

**风险**：
1. 数据库表不会被自动创建（需要 `alembic upgrade head` 或 `Base.metadata.create_all()`）
2. `lifespan.py` 中的 `init_all_databases()` 可能通过 `create_all()` 自动建表，但这不产生迁移历史

**建议**：
- 为新增模型生成 Alembic 迁移脚本
- 短期：确认 `init_all_databases()` 是否自动 `create_all()`，如果是则仅补充迁移脚本用于审计

---

### A11. 🟢 前端 Composable 层缺乏统一规范

**现状**：
- `src/views/quant-analysis/` 下各页面 composable 组织方式不一致：
  - `backtest-hub/composables/` — 按功能拆分为多个文件
  - `strategy/` — 逻辑直接写在页面组件中
  - `experiment/composables/useExperimentList.ts` — 单文件
- `src/composables/` 全局层有 `useMenuBadge`、`useScrollHint` 等，与量化模块的 composable 无统一规范

**风险**：
1. 新开发者不知道 composable 该放全局还是页面级
2. 页面组件中混合了 composable 调用和内联逻辑，可维护性下降

**建议**：
- 制定 composable 规范文档：
  - 全局 composable：跨模块复用，放 `src/composables/`
  - 页面 composable：单页面逻辑，放 `src/views/{module}/composables/`
  - 命名规范：`use{Feature}{Action}.ts`

---

## 二、架构一致性矩阵

| 维度 | Legacy 层 | DDD 层 | 一致性评估 |
|------|----------|--------|-----------|
| 路由定义 | `APIRouter` + 硬编码 prefix | `APIRouter` + `__router_meta__` | 🟡 不一致：两种注册风格 |
| 鉴权 | 部分 `Depends(get_current_user)` | 统一 `dependencies=[Depends(...)]` | 🟡 不一致：Legacy 漏洞多 |
| 数据模型 | `backend/models/` Pydantic | `apps/*/api/schemas.py` + `domain/entities.py` | 🔴 重复定义，无映射 |
| 数据访问 | 直接 `Session` + ORM | Repository 模式（部分 InMemory） | 🟡 不一致：Monitor 用内存 |
| Service 层 | `backend/services/` | `apps/*/application/services.py` | 🔴 重复，策略/回测/交易各有两套 |
| 错误处理 | 手动 `HTTPException` | Command Handler 统一异常 | 🟡 不一致 |
| 测试 | `backend/tests/` | 无 DDD 层测试 | 🔴 DDD 层零测试 |

---

## 三、修复质量评估

| 修复项 | 完成度 | 技术债等级 | 说明 |
|-------|-------|-----------|------|
| R1: comparison 持久化 | ✅ 完成 | 🟡 中 | JSON 字符串非 JSONB，驼峰转换手动 |
| R2: user_id 认证集成 | ✅ 完成 | 🟢 低 | `user: dict` 需类型化 |
| R3: Monitor 端点确认 | ✅ 完成 | 🟢 无 | 确认性工作 |
| R4: BASE 硬编码修复 | ✅ 完成 | 🟢 无 | 改用 API_PREFIX |
| R5: 事件 off() 清理 | ✅ 完成 | 🟡 中 | 只清理了 1/3 的事件 |
| R6: 废弃方法移除 | ✅ 完成 | 🟢 无 | 无外部调用者 |
| R7: 双轨制注释 | ✅ 完成 | 🟡 中 | 注释不够，需 ADR |
| R8: BacktestRequest 拆分 | ✅ 完成 | 🔴 高 | 兼容代码永久残留风险 |
| R9: 测试覆盖 | ✅ 完成 | 🟡 中 | DDD 层零测试，只覆盖了 Legacy |

---

## 四、优先级建议

### P0 — 立即处理（架构级风险）

| # | 问题 | 行动 | 预估 |
|---|------|------|------|
| A1 | 双轨制战略模糊 | 制定 Route Migration ADR | 1天 |
| A3 | 事件监听泄漏 | 统一清理 + useQuantEventBus composable | 1天 |
| A5 | 兼容代码残留 | 设定过期时间 + 添加 TODO | 0.5天 |

### P1 — 近期处理（一致性风险）

| # | 问题 | 行动 | 预估 |
|---|------|------|------|
| A2 | 三套模型层 | Pydantic `from_attributes` 统一映射 | 3-5天 |
| A4 | Store 职责漂移 | 拆分 quant-shared | 2天 |
| A6 | Monitor 内存仓储 | 复用 AlertRule ORM 或明确只读 | 2天 |
| A8 | 双重鉴权 | 文档化统一策略 | 1天 |

### P2 — 中期处理（技术债收敛）

| # | 问题 | 行动 | 预估 |
|---|------|------|------|
| A7 | API 层缓存 | 引入 SWR 或请求去重 | 3-5天 |
| A9 | comparison 技术债 | JSONB + Pydantic alias | 1-2天 |
| A10 | Alembic 迁移 | 生成迁移脚本 | 0.5天 |
| A11 | Composable 规范 | 编写规范文档 | 1天 |

---

## 五、与先前评审的对比

| 维度 | 2026-06-05 代码审查 | 2026-06-06 产品评估 | 本次架构评审 | 变化 |
|------|:---:|:---:|:---:|:---:|
| 安全性 | 4/10（12个阻断） | 7/10（风控完善） | 7.5/10 | +0.5 lifespan/XSS/fail-open 已修 |
| 功能完备性 | 7/10 | 8/10（后端） | 8/10 | = 无变化 |
| 架构一致性 | — | 6.5/10 | 5.5/10 | -1.0 双轨制/三模型层更深入分析 |
| 可维护性 | 5.5/10 | — | 6/10 | +0.5 修复后代码质量提升 |
| 代码质量 | 6/10 | — | 6.5/10 | +0.5 废弃方法移除、事件清理 |
| **综合** | **6.0** | **6.8** | **7.2** | **+0.4** |

---

## 六、核心结论

1. **修复是有效的** — 12 个阻断级问题已修复，应用现在可以安全启动和运行
2. **但修复是"逐层叠加"式的** — 每次修复都在原有架构上增加兼容层，而非收敛建模
3. **最大的架构风险不是某个具体 bug，而是"永远的过渡态"** — 双轨制路由、三套模型层、新旧参数兼容代码，这些"临时方案"如果不设定过期时间，就会变成永久架构
4. **建议的下一步**：不是继续修 bug，而是制定 **Architecture Decision Records (ADRs)**，明确每个"过渡态"的收敛路径和过期时间

---

*评审基于实际代码分析，涵盖后端 57 个路由模块、16 个 ORM 模型、14 个 DDD 应用、前端 9 个 Store、5 个事件总线事件、8 个量化页面。*
