# ADR-028: 双轨路由收敛排期与治理

| 字段         | 值                                            |
| ------------ | --------------------------------------------- |
| **Status**   | Accepted                                      |
| **Date**     | 2026-09-11                                    |
| **Deciders** | GStack Team                                   |
| **Tags**     | architecture, routing, dual-track, governance |

## Context

双轨制路由由 ADR-002（DDD 模块化单体）与 ADR-005（Legacy + DDD 双轨）确立。本 ADR 是对二者落地三年后**文档与代码漂移**的收口，并建立可执行的收敛治理规则。

### 实测事实（AST 扫描 `backend/routers/` 与 `backend/src/apps/*/api/`，2026-09-11）

**Legacy 轨道（`backend/routers/`）共 814 个端点装饰器，分布在 8 个子包：**

| Legacy 子包   |  端点数 | 是否有 DDD 等价域（已存在且规模更大）                             |
| ------------- | ------: | ----------------------------------------------------------------- |
| `quant`       |     247 | 部分：strategies(92)/backtest(319)/trading(393)                   |
| `market`      |     158 | 是：market_data(796)/market_insight(555) 已远超                   |
| `beef`        |     145 | 无（业务特殊）                                                    |
| `system`      |     145 | 部分：health/cache/logs/dict/upload 为基础设施；easyxt 为交易助手 |
| `sktime`      |      55 | 无（领域特殊）                                                    |
| `monitoring`  |      28 | 是：monitor(208)                                                  |
| `performance` |      19 | 部分：backtest                                                    |
| `gateway`     |      17 | 无（ws 网关）                                                     |
| **TOTAL**     | **814** | —                                                                 |

**DDD 轨道（`backend/src/apps/*/api/`）共 4810 个端点装饰器，18 个域。**

### 已确认的文档漂移（必须纠正）

1. **ADR-005 只枚举 4 个 Legacy 域**（Backtrader/Performance/Sktime/Beef），但 `router_registry._LEGACY_ROUTER_MODULES` 实际注册 **8 个**（多出 `quant`/`market`/`gateway`/`system`/`monitoring`）。
2. **`router_registry.py` 头部注释自相矛盾**：同一段既称"已冻结：backtrader/performance/sktime/beef"，又称"永久保留：Beef(59)、Sktime(21)"——`sktime` 同时出现在"冻结"与"永久"两列，且未区分。
3. **端点计数全 stale**：ADR-005 写 Beef 59/Sktime 21；`router_registry` 写"87 条路由"。实测为 Beef 145/Sktime 55/Legacy 合计 814 端点装饰器。
4. **ADR-002 状态更新写"3 个 Legacy 域（beef/sktime/shipping_freight）永久保留"**——但 `backend/routers/` 下**不存在** `shipping_freight` 包；shipping 已并入 `crawler/cattle_global`（DDD）。SYSTEM_ARCHITECTURE §1.1 同样误列 "含 shipping_freight"。
5. **SYSTEM_ARCHITECTURE §2.1** 只列 4 个 Legacy 域、注 Beef 59/Sktime 21，与实测不符。

ADR-005 自身已在「负面」中明确警告：**"如果长期不收敛，双轨制可能变成'永久双轨'，技术债持续累积"**。本 ADR 用权威分类 + strangler-fig 规则阻止该风险。

## Decision

### 1. 权威 Legacy 域分类（基于实测，取代 ADR-005/router_registry 的冲突描述）

| 类别 | Legacy 域 | 端点 | 策略 |
| --- | --- | --: | --- |
| **永久保留（不迁移 DDD）** | `beef` | 145 | 业务特殊，标记 `# legacy: permanent`，永不迁移 |
|  | `sktime` | 55 | 领域特殊，标记 `# legacy: permanent`，永不迁移 |
| **冻结·按需迁移（strangler-fig）** | `market` | 158 | DDD market_data/market_insight 已覆盖，优先收敛候选 |
|  | `monitoring` | 28 | DDD monitor 已覆盖，次优先 |
|  | `quant` | 247 | 与 strategies/backtest/trading 部分重叠，仅迁移确需变更的端点 |
|  | `performance` | 19 | 与 backtest 重叠，仅迁移确需变更的端点 |
|  | `system` | 145 | 基础设施类（health/cache/logs/dict/upload）保留；easyxt 交易助手评估后定 |
|  | `gateway` | 17 | ws 网关，保留 |
| **已并入 DDD（文档修正，非迁移）** | `shipping_freight` | — | 不再作为独立 Legacy 域；现位于 `crawler/cattle_global`（DDD） |

### 2. 收敛治理规则：Strangler Fig（绞杀者模式）

- **不强制全量迁移**。ADR-005 已定"不在当前规划内强制迁移"，且 <5 人团队不应承担 800+ 端点的big-bang 风险。
- **触发式迁移**：当某 Legacy 端点需要**实质性变更**（逻辑 bug 修复、新增字段、上游废弃、性能改造）时，顺手迁移到对应 DDD 域；纯装饰/紧急 hotfix 不强制。
- **每端点迁移四步**：① 在 DDD 域新增等价 controller；② 从 `router_registry._LEGACY_ROUTER_MODULES` 移除该模块/路由；③ 更新前端 Vite proxy（如有）；④ 加回归测试（DDD 单测 + 旧路径兼容断言）。
- **永久域（beef/sktime）永不进入迁移清单**。

### 3. 文档漂移纠正动作（本 ADR 附带执行）

- ADR-005 新增 Supplement（2026-09-11）：Legacy 域修正为 8 个，端点计数更新为实测值，永久域明确为 beef+sktime。
- ADR-002 状态更新追加（2026-09-11）：`shipping_freight` 已并入 `crawler/cattle_global`，永久 Legacy 域实为 beef+sktime。
- `router_registry.py` 头部注释：消除"冻结/永久"矛盾，改为引用本 ADR 的分类表。
- `SYSTEM_ARCHITECTURE.md` §1.1/§2.1/§3.1：修正 Legacy 域列表、永久域计数、移除 shipping_freight 误列。
- `backend/routers/beef/*.py` 与 `backend/routers/sktime/market_sktime_router.py`：加 `# legacy: permanent` 标记（落实 ADR-005 缓解措施 #2，IDE 可搜索定位）。

## Consequences

### 正面

- 终结 ADR-002/005/router_registry/SYSTEM_ARCHITECTURE 之间长达三年的分类与计数冲突，给出**单一权威事实源**。
- `# legacy: permanent` 标记让"哪些动不得"可被 IDE/CI 静态识别，防止误迁移。
- strangler-fig 把"800 端点迁移"转化为"每次变更顺手迁一个"，风险可控、完全可逆、与团队规模匹配。
- 后续若确需加速收敛，market 曾被视为天然的 pilot 候选——但 **ADR-029 已纠正该前提**：端点级审计证明 market 双轨并非「同功能新旧版」，legacy 与 DDD 端点路径不对齐、非冗余（不同限界上下文）、且 DDD market 未分层（555 端点散布于 domain/infra，`market_insight/api/` 为空）。**执行前需先做端点级领域映射 + 抽 DDD 干净 api 层**，且逐批次单独授权，不在本 ADR 自动范围。

### 负面

- 双轨并存状态在可预见的未来仍持续（这是 ADR-005 的既定妥协，非本 ADR 引入）。
- 需保持 ADR-005 缓解措施中的"季度评估"，否则标记会再次过时。

### 缓解措施

- 本 ADR 的分类表作为 `router_registry` 与 SYSTEM_ARCHITECTURE 的唯一引用基准。
- strangler-fig 迁移在 PR 中需标注 `ADR-028` 并列出迁移端点路径，便于 review 追溯。
- 季度复查：重新 AST 扫描端点计数，更新本 ADR 表格（如计数变化 >10% 则告警）。

## 关联

- ADR-002（DDD 模块化单体，确立 19 DDD 模块 + Legacy 永久域）
- ADR-005（双轨路由，确立永久保留/渐进迁移原则）
- ADR-027（跨模块依赖技术债治理，门禁 0 FAIL/0 WARN，见 ADR-027 Amendment）
- ADR-029（market 双轨收敛前提纠正：端点非冗余 / 路径不对齐 / DDD 未分层）
- `backend/core/router_registry.py`（双轨统一注册表）

## Amendment (2026-09-12): 端点计数对账

本 ADR 的端点数为 **2026-09-11 AST 快照**。market 域与 market_insight 域已于 2026-09-12 完成迁移（ADR-029A / ADR-031），为消除与后续 ADR 的计数口径冲突，在此对账（功能零丢失）：

| 域 | 本 ADR 快照 (09-11) | 实际交付口径 (09-12) | 来源 | 说明 |
| --- | --: | --: | --- | --- |
| Legacy `market` | 158 | **50** | ADR-029A | 实际迁移 28+1(WS) insight / 11 data_v2 / 5 minerva / 5 realtime，目录已删。158 为当时 AST 误计（混入域外/重复计数），以 50 为准 |
| DDD `market_insight` | 555 | **29** | ADR-031 | 重构前 555 为散落于 domain/infra 的装饰器总数；抽出干净 `api/routers/` 层后为 28 HTTP + 1 WS = 29，冗余在重构中归并/消除，非功能丢失 |
| DDD `market_data`（market 子域） | — | **21** | ADR-029A | product_catalog 11 + minerva 5 + realtime 5 |

**计数方法论（统一）**：本系列 ADR 的「端点数」= FastAPI 路由装饰器（`@router.get/post/...`）的 AST 计数；不同 ADR 因**扫描范围**（legacy 目录 vs DDD 域全量 vs 干净 api 层）与**时间点**不同，数字不可直接相加比较，以各 ADR 交付时的权威计数为准。
