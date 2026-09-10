# ADR-025: 后端异步事件总线落地（采集→归一化→分析解耦）

| 字段 | 值 |
| --- | --- |
| **Status** | Accepted |
| **Date** | 2026-09-11 |
| **Deciders** | 软件架构师 / GStack Team |
| **Tags** | eventbus, decoupling, modular-monolith, async, architecture |
| **Supersedes / Relates** | 关联 ADR-002（§3 异步走 EventBus）、ADR-003（仅前端 mitt）、ADR-008（可选独立部署 / rabbitmq 跨进程逃生舱）、ADR-016（DDD 编排豁免） |

## Context

ADR-002 §3 已规定跨域通信「同步走 Repository 接口，异步走 EventBus」。但实测发现该机制**后端从未落地**：

- `backend/core/events/event_bus.py` 是一个**成熟实现**（233 行）：进程内 `EventBus` 单例，支持同步 `publish()` 与异步 `apublish()`，线程安全 + 协程安全，自动从 `contextvars` 注入 `request_id`（经 `backend.core.middleware.request_id`），并内置 4 个 Prometheus 指标（`event_bus_published_total` / `event_bus_handled_total` / `event_bus_handlers` / `event_bus_handler_errors_total`）；单个 handler 异常不阻断其他 handler（隔离）。
- `backend/core/events/models.py` 已定义 `EventType` 枚举（quant._ / monitor._ / market._ / system._）与 `DomainEvent` 数据类（含 `request_id`、`metadata`、`timestamp`）。
- `CRAWL_COMPLETED = "market.crawl_completed"` 等采集相关事件类型**已预留**。
- `backend/src/infrastructure/message_queue/rabbitmq.py` 已存在，作为未来跨进程传递的逃生舱（对应 ADR-008 独立部署）。

**但实测 `backend/src/apps/**`对`event_bus`单例的引用数为 0**（仅`strategies/application/factor_strategy_bridge.py`引用了`domain_events` 模型 1 处）。即：事件总线基础设施齐备，却没有消费者/生产者。

**这直接造成了可观测的架构症状**（见 `docs/architecture/PHASE0-conformance-audit.md`）：

- `market_data ↔ market_insight` 跨域引用（12 条集中在 market_data 的 `market_insight_service.py` facade + 反向 1 条仅位于测试文件）——经事件解耦是可选优化，非硬违规（详见 PHASE0 报告修订）。
- 跨域副作用（缓存失效、读模型刷新）只能靠模块直接 import 对方内部完成，催生了边界违规。

ADR-003 的 EventBus 仅覆盖**前端** mitt（authEventManager / QuantEventBus / businessEventManager），**不涉及后端**。因此后端异步解耦是一个明确的待决策缺口，不是「缺事件总线」。

## Decision

正式**采用既有的 `backend/core/events/event_bus.py` 作为后端跨域异步解耦的授权机制**（此前处于未落地状态），并按下述约束推进：

1. **进程内优先（模块化单体）**：在独立部署前，所有跨域异步通信走进程内 `event_bus` 单例。跨进程传递（rabbitmq）仅作为 ADR-008 独立部署时的逃生舱，不在单体模式启用。
2. **试点链路**：先打通 `crawler 采集完成 → 归一化（P3 列名归一化真相点）→ 分析/读模型刷新`：
   - 采集上下文完成时 `publish(DomainEvent(type=EventType.CRAWL_COMPLETED, ...))`；
   - 归一化订阅 `CRAWL_COMPLETED`，完成后 `publish` 新增事件 `market.normalized`（须在 `EventType` 枚举补充）；
   - 分析 / 读模型构建订阅 `market.normalized` 异步刷新物化视图。
3. **事件类型扩展**：在 `core/events/models.py` 的 `EventType` 中按域补充采集/归一化/分析相关类型（编码规则 `{域}.{动作}`，与现有一致），**不另起炉灶**。
4. **只承载跨域副作用，不承载同步读路径**：Dashboard 等读路径仍走 Repository/API（ADR-004 / ADR-019），事件只用于「某事发生后触发另一域的副作用」（缓存失效 `CACHE_INVALIDATED` 已存在、读模型刷新等）。
5. **订阅在启动期注册**：各 app 的订阅在 `core/app_factory.py` 或模块 bootstrap 中统一注册，避免分散隐式订阅导致不可追溯。
6. **单一真相源（延后）**：`core/events/` 与 `src/shared/events/` 是两套**不兼容**的事件总线实现（前者用 `EventType` 枚举单例，后者用类名字符串 + `get_event_bus()`），并非简单重复定义；`strategies` 仍依赖后者。试点仅采用 `core/events`，不删除后者；统一为单一来源作为后续独立 ADR，避免高风险删除。

## Consequences

### 正面（得到）

- **真正解耦**：采集/归一化/分析不再直接互调，可独立演进与测试；`market_data↔market_insight` 循环可经事件打破。
- **失败隔离**：单 handler 异常仅记日志 + 指标，不阻断发布方与其他 handler（已实现）。
- **可重放 / 可观测**：事件天然带 `request_id` + Prometheus 计数，故障可定位；未来跨进程提取时 rabbitmq 已就绪。
- **可逆**：进程内实现，回归直接调用代价低；未引入新依赖。

### 负面（放弃 / 需承担）

- **必须处理幂等**：handler 必须幂等（用 `event.request_id` / `aggregate_id` + 幂等写），重放或重复投递不能产生副作用。
- **顺序不保证**：进程内 `EventBus` 按注册顺序同步执行同类型 handler，但**不保证跨事件的全局顺序**——事件须设计为相互独立的事实，不能假设「先 A 后 B」。
- **间接性**：相比直接调用，调试跨域副作用需多跳一层；靠启动期集中注册 + 指标缓解，而非消除。
- **启动期注册成本**：需在 bootstrap 显式接线，遗漏则静默无订阅（建议加启动自检：关键事件必须有 ≥1 handler）。

### 风险

- `core/events` 与 `src/shared/events` 是**两套不兼容**的事件总线实现（试点只用前者，后者供 `strategies`）；统一为单一来源属后续独立决策，不在本 ADR 落地范围内。
- 若事后某上下文被提取为独立部署（ADR-008），进程内事件需切换 rabbitmq；届时应以本 ADR 的机制为起点做最小改造，而非重写。

## 决策确认（2026-09-11 执行）

两个待确认项已拍板：

1. **启动期订阅自检：开启**。`crawler/events.py::assert_required_subscriptions()` 在 `core/lifespan.py` 启动期调用，关键事件（CRAWL_COMPLETED）无 handler 则记录错误；环境变量 `EVENTBUS_STRICT=1` 时升级为启动中止（试点默认非严格，保证可回退）。
2. **分析侧事件类型一并补齐**：已在 `EventType` 增加 `market.normalized` 与 `analytics.read_model_stale`。

## 试点落地（2026-09-11）

- 事件类型：`core/events/models.py` 增加 `NORMALIZED` / `READ_MODEL_STALE`。
- 生产者：`crawler/cattle_global/infrastructure/base_collector.py::collect()` 成功后 `publish(CRAWL_COMPLETED)`（防御性包裹，失败不拖累采集）。
- 消费者：`crawler/events.py::handle_crawl_completed` 订阅 `CRAWL_COMPLETED`（试点仅日志 + 指标，无数据副作用），`register_crawler_event_subscriptions()` 在 `core/lifespan.py` 启动期注册。
- 归一化 / 分析侧 handler 为后续接入点（订阅 `market.normalized` → 刷新读模型），本试点不触发数据写。

---

**状态**：Accepted。试点链路已接线（crawler→事件总线→handler），归一化 / 分析副作用 handler 待后续按需接入。
