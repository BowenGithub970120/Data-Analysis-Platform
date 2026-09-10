# ADR-026: 后端事件总线统一（core/events 单一真相源）

## Status

Proposed

## Context

后端存在**两套不兼容的事件总线实现**，均在生产/测试中被引用：

1. **`backend.core.events`（成熟实现，ADR-025 采用）**
   - `core/events/models.py`：`EventType` 枚举（值形如 `"{域}.{动作}"`，如 `market.crawl_completed`）、`DomainEvent` dataclass（`type: EventType` / `aggregate_id` / `payload: dict` / `request_id` / `event_id` / 时间戳）。
   - `core/events/event_bus.py`：`EventBus` 以 `EventType` 枚举为键；支持同步 `publish` + 异步 `apublish`；线程/协程安全；自动注入 `request_id`；Prometheus 指标（`event_bus_published_total` 等）；handler 异常隔离；`get_handler_count` / `clear`。
   - `core/events/__init__.py`：重导出 `event_bus, DomainEvent, EventType`（已于 ADR-025 试点修复缺失导出）。
   - 生产引用：`core/tasks/task_queue.py`、`src/apps/crawler/events.py`（ADR-025 试点）、`core/lifespan.py` 启动期注册。

2. **`backend.src.shared.events`（旧式实现，类名字符串总线）**
   - `src/shared/events/domain_events.py`：`DomainEvent` 基类（`event_id: UUID` / `occurred_on` / `event_type` = **类名字符串** / `to_dict`）；`EventBus` 以事件**类名字符串**为键（非枚举）；`get_event_bus()` 单例 + `publish_event` / `subscribe_event` 快捷函数；**无指标、无 request_id、无异步**。
   - 生产引用（实测 grep）：**仅 1 个** —— `src/apps/strategies/application/factor_strategy_bridge.py`，且只使用 `subscribe_event` 订阅 `FactorCalculated`（`strategies/domain/events.py` 中的事件类，继承自 shared `DomainEvent`）；handler 读取 `event.factor_id` / `event.factor_name`（属性，非 `payload` 字典）。
   - 测试引用：`tests/test_factor_shared_boost.py` 用 shared `DomainEvent` 作泛型测试事件基类（定义自有 `TestEvent` 子类）。

### 冲突点

- 键类型不兼容：core 用 `EventType` 枚举，shared 用类名字符串 → 「发 core 定义、收 shared 定义」无法匹配，跨总线订阅失效。
- 能力不对称：core 有指标/request_id/异步，shared 无 → 统一到 core 才能贯通 ADR-025 的可观测性（correlation_id 追踪）与未来异步 handler。
- 漂移风险：新代码必须二选一，已有 ADR-003（仅前端 mitt）未覆盖后端，开发者无统一指引。

ADR-025 已选定 `core/events` 作为授权后端异步总线并试点落地（crawler→normalize→analytics）。本 ADR 决定两套后端总线如何收口，避免长期双轨漂移。

## Decision

**采用 `backend.core.events` 为后端事件总线的单一真相源（single source of truth）。**

1. **`src/shared/events` 降级为防腐适配层（anti-corruption adapter）**，薄封装 `core/events`：保留 `DomainEvent` / `EventBus` / `get_event_bus` / `subscribe_event` / `publish_event` 符号，但内部委托 `core/events` 的 `event_bus` / `DomainEvent` / `EventType`。这样 `factor_strategy_bridge.py` 等既有 importer **无需改 import 路径即可编译通过**（可逆、零中断）。
2. **迁移 `factor_strategy_bridge.py`**（唯一生产消费者）：
   - `FactorCalculated` 事件类改为继承 `core/events.DomainEvent`，事件类型注册为 `EventType.FACTOR_CALCULATED = "strategies.factor_calculated"`。
   - `subscribe_event(FactorCalculated, handler)` 改为 `event_bus.subscribe(EventType.FACTOR_CALCULATED, handler)`。
   - handler 读取 `event.factor_id` → 改为 `event.payload["factor_id"]`（shared 用属性、core 用 payload 字典，是**唯一真实签名变更**，需同步改 handler 与事件构造点）。
3. **测试代码** `test_factor_shared_boost.py` 的泛型测试事件基类随适配层一并重定向（测试代码，低风险）。
4. **不删除 `src/shared/events` 目录**（用户铁律：删除前先备份），通过适配层保活，待所有 importer 迁移完成且稳定一个发布周期后再评估废弃。

> 落地前提：先做第 1 步适配层（纯转发、零行为变更），再分批做 2–3 步迁移；每步独立验证（ruff + 针对性 pytest）。

## Options Considered

| 选项 | 描述 | 得 | 舍 |
| --- | --- | --- | --- |
| **A（采用）：core/events 单一真相源 + shared 适配层** | shared 薄封装 core，先保活再迁移 | 一套总线、指标/request_id/异步贯通、与 ADR-025 同向、迁移可逆 | 需改 `factor_strategy_bridge` 的 handler 读参（payload 字典）；适配层短期有间接开销 |
| B：保留双轨，明确边界 | shared=进程内 DDD 域事件，core=技术 pub/sub，文档划界 | 零迁移、尊重既有 DDD 事件类 | 双总线长期维护、漂移风险、新代码仍要二选一 |
| C：直接废弃 shared，全量迁移 | 无适配层，importer 全改 | 最干净 | 一次性改动面大、回归风险高、不可逆 |

选 A：可逆（适配层可回退）、低中断（1 个生产 importer）、且锁定 ADR-025 已选总线。

## Consequences

- **变易**：后端事件总线收敛为一处真相点，跨域订阅不再因键类型不兼容而静默失效；ADR-025 的可观测性（request_id 追踪、Prometheus 指标）覆盖 strategies 域。
- **变难**：`factor_strategy_bridge` handler 需从 `event.factor_id` 改为 `event.payload["factor_id"]`，是真实契约变更，须同步改事件构造点与 handler；`strategies/domain/events.py` 的 `FactorCalculated` 类层级变动。
- **暂不处理**：前端 `src/shared/events` 之外的 DDD 领域事件（如 `strategies/domain/events.py` 其他事件类）的归属，留待迁移 `factor_strategy_bridge` 时一并梳理。

## 待确认（拍板前需回答）

- 是否接受「先适配层保活、再分批迁移」的节奏？（建议接受，可逆、低风险）
- `factor_strategy_bridge` handler 读参改为 `payload` 字典的迁移，是否随本 ADR 一并落地，还是单独提交？（建议单独提交，便于二分回归）

---

**状态**：Proposed。落地后此处标注 Accept，并回填迁移后的实测接入口与回归结果。关联 ADR-025（后端异步事件总线试点）、ADR-003（事件总线解耦，原仅前端 mitt）、ADR-016（DDD 编排豁免）。
