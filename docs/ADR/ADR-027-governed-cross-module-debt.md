# ADR-027: 跨模块依赖技术债治理（5 条已知 WARN）

## Status

Accepted

## Context

Phase 0 架构一致性审计 + 落地完成后，`scripts/architecture_check.py --cross-module` 门禁实跑结果为 **0 FAIL / 5 WARN**（2026-09-11 实测）。0 FAIL 说明「未经批准的新跨模块依赖」已被门禁彻底挡住（任何不在 `ALLOWED_CROSS_APP_DEPS` 白名单的 app→app import 即判 FAIL）；但仍有 5 条**历史已有的、经审计确认的**依赖以 WARN 暴露，尚未被正式「认领」为受治理技术债。

这些 WARN 此前只是脚本里的一行告警，没有归属、没有缓解方案、没有收口时间表，属于「漂移状态」。一旦团队规模扩大或新人接手，极易被误判为「可接受」而悄悄再生同类依赖。

5 条 WARN 的精确事实（file:line 来自 AST 实测，非推测）：

| # | 依赖边 | 位置 | 性质 |
| --- | --- | --- | --- |
| 1 | `market_data.infrastructure.beef_service` → `crawler.domain.services.CrawlerProcessService` | `beef_service.py:668,674`（函数内惰性 import，仅 `start_crawler`/`stop_crawler` 两方法） | infra→domain（跨模块碰他域 domain 层） |
| 2 | `market_data.infrastructure.market_insight_service` → `market_insight.domain.config` | `market_insight_service.py:17`（模块顶层） | infra→domain |
| 3 | `market_data.infrastructure.market_insight_service` → `market_insight.domain.constants` | `market_insight_service.py:25`（模块顶层） | infra→domain |
| 4 | `market_data.infrastructure.market_insight_service` → `market_insight.domain.registry` | `market_insight_service.py:28`（模块顶层） | infra→domain |
| 5 | `market_data.infrastructure.market_sktime.forecast` → `backtest.infrastructure.finance_metrics` **+** `backtest.infrastructure.regime_service` → `market_data.infrastructure.easyxt.core.data_api` | `forecast.py:16` / `regime_service.py:16` | **循环依赖**（两条皆 infra→infra，各自在白名单，但合起来成环） |

第 5 条是真正的设计债：`market_data` 与 `backtest` 互相跨边界指对方的 infrastructure。

## Decision

1. **正式认领这 5 条 WARN 为「受治理技术债」**，本 ADR 为唯一归属记录，逐条带 file:line 与性质。
2. **门禁维持 WARN，不升 FAIL**：避免 CI 变红阻断交付；新增的「未经批准跨模块依赖」仍判 FAIL（已生效），即技术债**只减不增**，现有 WARN 不会悄悄再生。
3. **第 1–4 条（infra→domain）缓解策略**：facade 不应直接碰他域 domain 层，正确 seam 是经目标模块的 `application` 层或 `backend.src.shared` 共享内核。当前为低风险观察态， **不强制立即重路由**；若后续触发重路由，须目标模块先暴露对应 seam（application/service 或 shared 常量），并补回归测试。
4. **第 5 条（循环）缓解策略**：列为**后续有界上下文设计决策**，不在本 ADR 内盲改。两条候选拆解路径（择一）：
   - **抽共享内核**：将 `backtest.infrastructure.finance_metrics` 与 `market_data.infrastructure.easyxt.core.data_api` 中「被对方消费的部分」下沉到 `backend.src.shared`（或新建 `backend/src/apps/_shared_metrics`），两模块改指共享内核，环自然断开。
   - **单向反转**：保留 `market_data → backtest`（forecast 复用回测指标），将 `backtest → market_data` 改为经事件/端口（ADR-025 后端事件总线）异步获取行情，而非直接import infrastructure。两条路径均触及 `forecast` / `regime_service` / `beef crawler` 启动等运行路径，须配套回归测试后再落地，故**刻意延后**、作为独立排期项（见 Consequences）。
5. **新建 PHASE0 审计文档命名澄清**：`docs/architecture/PHASE0-conformance-audit.md` 的「Phase 0」**不是** `roadmap.md` 的 Phase 0（设计系统），而是本 session 的临时审计代号，已在文档顶部注明，避免与路线图阶段编号混淆。

## Consequences

**变得更容易：**

- 5 条历史依赖从「漂移告警」变为「受管控、可审计」状态，新人接手时一眼可知其性质与缓解方案。
- 门禁「只减不增」：任何新跨模块依赖若不在白名单即 FAIL，现有 WARN 不会再生。
- 为 Phase 9（云原生）扫清了架构透明度障碍——循环依赖已被显式记录并给出拆解路径。

**变得更难 / 代价：**

- CI 仍保留 5 条 WARN（非全绿），需团队接受「受治理债」这一中间态，而非追求门禁 0/0。
- 第 5 条的真正拆解仍需一次有意识的重构（抽共享内核或单向反转），本 ADR 不消灭它，只治理它。

**关联：**

- ADR-016（DDD 编排豁免，白名单来源）
- ADR-025 / ADR-026（后端事件总线，第 5 条候选拆解路径之一）
- `scripts/architecture_check.py`（门禁实现，`ALLOWED_CROSS_APP_DEPS` + WARN 逻辑）
- `docs/architecture/PHASE0-conformance-audit.md`（审计事实基线）
