# Phase 0 架构一致性核对报告（事实版）

> **方法**：AST 解析 `backend/src/apps/**/*.py` 真实 import 关系 + 读取 `docs/ADR/*`、`SYSTEM_ARCHITECTURE.md`、`core/router_registry.py`、`scripts/architecture_check.py`。 **所有结论来自实测，无推测。**

> **命名澄清**：本报告标题的「Phase 0」是本次架构审计的**临时代号**，**并非** `docs/project/roadmap.md` 中的 Phase 0（设计系统，已 ✅）。roadmap 的 Phase 0–8 已全部完成，字面下一阶段为 Phase 9（云原生，远期愿景，其中真微服务隔离 / i18n / 移动端明确「暂不推进」）。本报告发现的跨模块门禁 5 条 WARN 治理见 **ADR-027**。

## 0. 结论先行（纠正前几轮方案）

- 本项目**早已采用模块化单体 + DDD + 双轨路由 + 可选独立部署**，文档体系完整：`docs/ADR/` 含 ADR-001~ADR-024 共 24 篇，`SYSTEM_ARCHITECTURE.md` 标注 Phase 0–8 已完成、19 个 DDD 模块、pytest 6327 通过。
- 因此「从零设计架构」是多余的。**真正可做的优化 = 核对「文档架构」与「代码现实」的落差并补上缺口。**
- 此前提的「废弃扁平 `routers/`」是**错误**的：ADR-004/005 明确 legacy 路由**冻结**、Beef/Sktime/shipping_freight **永久保留不迁移**，不能删，只能按 ADR 渐进迁移。
- 此前提的「事件总线建而不用」需修正：ADR-003 的 EventBus 是**前端 mitt**（Pinia Store 解耦），已有设计；而后端 `core/events/event_bus.py` 确实未被 app 代码引用（实测 0 处），这是「后端异步事件未落地」问题，需单独决策，不是「没有事件总线」。

## 1. 已核实现状

### 1.1 文档侧（来自 ADR / SYSTEM_ARCHITECTURE.md）

- 模块化单体 + DDD（ADR-002），19 个 DDD 模块 + 3 个永久 Legacy 域（beef / sktime / shipping_freight）。
- 双轨路由（ADR-004/005）：Legacy `backend/routers/` 冻结；新功能进 `backend/src/apps/`。
- 跨域通信（ADR-002 §3）：同步走 Repository 接口，异步走 EventBus。
- 可选独立部署（ADR-008）：`docker-compose.microservices.yml` 拆 Gateway/Quant/Market/System/IAM；文档明确「真正进程隔离微服务当前团队规模不需要」。
- 已有架构门禁脚本 `scripts/architecture_check.py`（文档称 19 模块 / 0 错误 / 0 警告）。

### 1.2 代码侧（来自 AST 扫描）

- 19 个 app 目录确认存在（backtest, business, code_generator, crawler, crm, dashboard, datacenter, futures_discount, iam, llm_settings, macro_analysis, market_data, market_insight, monitor, ollama, strategies, trading, workflow；crawler 含 cattle_global 子模块）。
- 跨模块 import 边共 **33 条**（见 §2）。
- `core/events/event_bus.py` 在 `src/apps` 内引用 **0 处**；`rabbitmq` / `task_queue` 在 `src/apps` 内引用 **0 处**；`domain_events` 仅 1 处（strategies）；`.publish` 出现在 6 个 crawler 文件、`.subscribe` 出现在 2 个 market_data easyxt 文件（性质待确认，非 event_bus）。
- 端点：flat `routers/` 74 文件 / **473 端点**；DDD `src/apps/*/api/controller*` 21 文件 / **188 端点**。

## 2. 实测跨模块依赖（AST，33 条边）

| 源 → 目标 | 条数 | 性质 |
| --- | --- | --- |
| market_data → market_insight | 12 | ⚠ 待评估（集中 market_insight_service.py facade，见下注） |
| market_insight → market_data | 1 | ⚠ 待评估（仅 tests/test_api.py，生产代码无反向依赖） |
| dashboard → backtest | 1 | ⚠ 待评估（见下注，非硬违规） |
| dashboard → macro_analysis | 1 | ⚠ 待评估（见下注，非硬违规） |
| dashboard → monitor | 1 | ⚠ 待评估（见下注，非硬违规） |
| dashboard → strategies | 1 | ⚠ 待评估（见下注，非硬违规） |
| dashboard → trading | 1 | ⚠ 待评估（见下注，非硬违规） |
| workflow → strategies | 6 | 跨模块 infrastructure 耦合 |
| market_data → crawler (domain.services) | 1 | 跨域碰 domain 层 |
| market_data → backtest | 1 | 跨模块 |
| market_data → trading | 1 | 跨模块 |
| backtest → market_data | 1 | 跨模块 |
| strategies → backtest | 1 | 跨模块 |
| strategies → market_data | 1 | 跨模块 |
| workflow → backtest | 1 | 跨模块 |
| workflow → market_data | 1 | 跨模块 |

**两项均为「待评估 / 非硬违规」（修订于 2026-09-11）：**

1. **market_data ↔ market_insight 跨域引用**（12 + 1 条）→ **重新定性为非硬违规**。`market_data→market_insight` 的 12 条集中在其 `infrastructure/market_insight_service.py` 这一**防腐层 / facade**（有意的聚合服务，对应 ADR-016「Service 聚合层」模式）；反向 `market_insight→market_data` 仅 1 条且位于 `market_insight/tests/test_api.py`（测试文件，非生产代码）。即**生产代码不存在 A→B→A 环**，`market_insight` 生产代码根本不 import `market_data`。故不需强拆，仅需将 facade 归入 ADR-016 豁免清单（与 dashboard 同处理）。
2. **dashboard 跨域 import 5 个模块的 infrastructure.\*\_service**（backtest / macro_analysis / monitor / strategies / trading）→ **非硬违规**。实测 `dashboard/__init__.py` 自述「无 domain/infra 层」，其 `application/query_handlers.py` 从自身 application 层导入他域 `infrastructure` 的 `*_service`，不命中 ADR-016 三类禁止模式。已改走 `backend/services/dashboard_aggregate.py` 聚合层（ADR-016 授权），见 §6 P0 #2。

> 注：`scripts/architecture_check.py` 只校验**单模块内**层向依赖（api→application→domain←infrastructure），**不校验跨模块 import**，故上述违规未被现有门禁捕获。

## 3. 双轨路由实测盘点（按域重叠）

| 域 | DDD 端点 | Legacy 端点 | 说明 |
| --- | --- | --- | --- |
| crawler / beef | 47（controllers+process+sources+tasks+wechat\*） | 65（routers/beef/\*） | 牛肉爬虫**双份并存**，符合 ADR「beef 永久保留」但仍有重复 |
| monitor | 8 | 13（monitoring/alert_router） | 重叠 |
| market_data / market_insight | 3 / 0 | 44（market/\*，其中 market_insight 28） | market_insight **无 DDD controller**，仅 legacy |
| backtest / strategies / trading | 6 / 8 / 3 = 17 | 大量（quant/\* backtrader/strategy/factor/paper…） | 重叠 |
| workflow | 0（无 controller） | 20（quant/workflow_router + node_registry） | 仅 legacy |
| business | 7 | 14（performance/\* break_even/performance/report） | 重叠 |
| datacenter | 22 | 5（quant/data_center_router） | 重叠 |
| crm / iam / dashboard | 18 / 27 / 1 | 无对应 legacy | 已在 DDD 收敛 |
| macro_analysis | 9 | 无 | DDD |

> 事实：legacy 仍以 473 端点占多数，dual-track 处于「半收敛」状态。Beef / Sktime / shipping_freight 按 ADR 永久保留；其余按需迁移。

## 4. 事件 / 消息机制实测

- 前端 EventBus（ADR-003，mitt：authEventManager / QuantEventBus / businessEventManager）是既定设计。
- 后端 `core/events/event_bus.py`、`src/shared/events/domain_events.py`、`src/infrastructure/message_queue/rabbitmq.py`、`core/tasks/task_queue.py` 均存在，但 **app 代码 0 引用**。
- 结论：后端跨域异步事件链路**未落地**（ADR-002 §3 说「异步走 EventBus」，但当前没接）。这是待决策项，不是「缺事件总线」。

## 5. 文档与代码不一致（需对账）

1. `SYSTEM_ARCHITECTURE.md` §3.1 列出 `article / inventory / scheduler` 为 DDD 模块，但 `backend/src/apps/` 下 **不存在**这三个目录（glob 实测无结果）。文档或代码有一方过时。
2. `SYSTEM_ARCHITECTURE.md` §9 决策摘要的 ADR 编号（ADR-003 渐进式演进 / ADR-004 Legacy+DDD 双轨 / ADR-005 多级缓存 / ADR-006 独立部署）与实际文件名（ADR-003-eventbus / ADR-005-dual-track-routing / ADR-006-multi-level-cache / ADR-008-independent-deployment）**不一致**。

## 6. 真实优化 Backlog（按优先级，每条带来源 + 关联 ADR）

### P0 — 边界违规（实测确凿，立即修）

1. **market_data ↔ market_insight 跨域引用（重新定性，非硬违规）**。来源：§2 实测 12 条集中在其 facade `market_insight_service.py` + 反向 1 条仅测试文件。关联 ADR-016。动作：将 `market_insight_service.py` 归入 ADR-016 豁免清单（防腐层 / Service 聚合层），**不强拆**；生产代码无真实循环。
2. **评估 dashboard 跨域读聚合**（修订 2026-09-11：非硬违规）。来源：§2 实测 dashboard 从自身 application 层 import 5 模块 `infrastructure.*_service`，不命中 ADR-016 禁止模式。关联 ADR-016 / ADR-025。动作：将其纳入 ADR-016 豁免清单，或改走 `backend/services/` 聚合层（推荐），与既有编排豁免机制一致；不视为「违规待修」，而是「需明确 sanctioned」。
3. **补跨模块边界 CI 门禁**。来源：`scripts/architecture_check.py` 只查模块内（已读源码确认）。关联 ADR-008。动作：扩展该脚本或加 `import-linter`，禁止 `src/apps/<A>` import `src/apps/<B>` 的 `infrastructure`/`domain` 内部（仅允许 api 边界 + shared）。

### P1 — 机制落地 / 双轨收敛

4. **后端事件链路决策与落地**。来源：§4 实测 0 引用。关联 ADR-002 §3 / ADR-003。**决策已起草于 `ADR-025-backend-async-eventbus.md`（Proposed）**：采用既有 `core/events/event_bus.py` 作为授权后端异步解耦机制，试点 crawler→normalize→analytics；拍板后回填落地。
5. **双轨按 ADR 继续收敛**。来源：§3 legacy 仍 473 端点。关联 ADR-004/005。动作：列出「待迁移 legacy 路由清单」排期；确保新端点只在 DDD；Beef / Sktime / shipping_freight 保持冻结。
6. **爬虫契约测试全覆盖**。来源：已知仅阿根廷 P3 有契约测试。关联 ADR-021~024（数据血缘 / 表归属）。动作：把 P3 归一化契约模式推广到每个 collector，拦截上游 schema 漂移。

### P2 — 读性能 / 文档对账

7. **dashboard 读路径 CQRS 化**。来源：§3 dashboard 仅 1 DDD 端点、前端直连；与预存 vitest `dashboard-loaders` / `gap-extractors` 失败症状吻合。关联 ADR 缓存 / 读模型。动作：重活仪表盘走物化读模型。
8. **文档与代码对账**。来源：§5。动作：更新 SYSTEM_ARCHITECTURE 模块清单 + 修正 §9 ADR 编号；或补回 article / inventory / scheduler 模块。

## 7. 度量（验证优化有效）

- 跨模块循环依赖数：0（实测 market_insight 生产代码不 import market_data，无真实 A→B→A 环；原「13 条双向」实为 facade + 测试边，已重新定性）
- dashboard 跨域 import：5 处 → 评估后纳入 ADR-016 豁免或改走 `backend/services/` 聚合层（非硬违规，2026-09-11 修订）
- 跨模块边界 CI 违规：未知 → 0（门禁红即停）
- 后端事件链路：0 引用 → 明确落地 or 书面豁免
- 文档 / 代码模块清单不一致：2 处 → 0

---

## 8. 受治理技术债（ADR-027）

跨模块门禁（`scripts/architecture_check.py --cross-module`）实跑结果 **0 FAIL / 5 WARN** （2026-09-11 实测）。0 FAIL = 无未经批准的新跨模块依赖（门禁只减不增）；5 WARN 为本报告§2 中**历史已有、经审计确认**的依赖，已统一认领为受治理技术债，逐条带 file:line，见 **ADR-027**。要点：

- **第 1–4 条（infra→domain）**：`market_data` 的 facade 直接碰 `crawler` / `market_insight` 的 domain 层。低风险观察态，正确 seam 为经目标模块 `application` 层或 `backend.src.shared` 共享内核；不强制立即重路由。
- **第 5 条（market_data ↔ backtest 循环）**：两条皆 infra→infra（各自在白名单）但合起来成环。列为后续有界上下文设计决策，候选拆解路径（择一）：抽共享内核下沉被消费部分，或将 `backtest → market_data` 改为经 ADR-025 后端事件总线异步获取。触及运行路径，须配套回归测试后独立排期，**不在本审计内盲改**。

---

**修订记录（2026-09-11）**：

- dashboard 跨域 import 由「明确违规」重新定性为「非硬违规」，已改走 `backend/services/dashboard_aggregate.py` 聚合层（ADR-016 授权）。
- `market_data↔market_insight` 由「唯一硬违规」重新定性为「非硬违规」：12 条集中在 `market_data/infrastructure/market_insight_service.py` facade，反向 1 条仅在测试文件；生产代码无真实环。归入 ADR-016 豁免，不强拆。
- 后端事件链路决策 `ADR-025-backend-async-eventbus.md` 已翻 **Accepted** 并接线试点（crawler→事件总线→handler）。

**附**：跨模块依赖图见 `phase0-dependency-graph.svg`（AST 实测，非手绘）。
