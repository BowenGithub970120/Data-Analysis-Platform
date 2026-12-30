# ADR-049: 模块边界硬化 —— 为"可能加人"做结构准备

## Status

Proposed

> **与既有规划的关系**：本 ADR 属 2026-09-28 演进层规划，编号 049（非 037）。2026-09-25 蓝图预留的 037 原指 UnitOfWork（现已以 H01 实现）。本 ADR 的"模块边界硬化"是蓝图未单独成文、但用户明确提出的"可能加人"诉求所衍生的新主题，故另立 049。

## Context

27 个 DDD app、212 路由、单人开发。功能吞吐的真正瓶颈是 **bus factor = 1**。若直接加人而不硬化边界，两人共抢一份 SQLite 真相源 → 合并/冲突地狱，吞吐反降。已有优势：`architecture_gate` 强制 app 间仅引 `api/`，分层清晰。缺口：无契约测试保护跨 app 接口、无 CODEOWNERS/评审门、无"每 app 可独立部署/独立开发库"的能力。

## Decision

1. **跨 app 契约测试**：把 `api/` 暴露面固化为契约（请求/响应 schema + 不变量），作为 `architecture_gate` 的运行时补强；改 app 内部不影响他者，改 `api/` 必须过契约。
2. **CODEOWNERS + 评审门（即便目前只有你）**：现在就建，为第二人落地零成本；也倒逼每个 app 有明确的"负责人/边界"。
3. **每 app 部署/开发单元**：让单个 app 可在独立进程/独立 dev 库下跑通（连接模型已支持 per-db），第二人能端到端拥有一个 app 而不碰他人库。
4. **保留 SQLite 共享真相源**，但通过 DATA-CATALOG（ADR-035）把"谁能写哪几个库"显式化，避免协作时写冲突。

## Consequences

- **更易**：加人后并行不撞车；边界变更有契约兜底；代码归属清晰。
- **更难**：契约测试与 CODEOWNERS 是持续维护成本；每 app 独立库策略需处理共享只读数据的访问方式。
- **放弃**：当前"全盘一把梭、想改哪改哪"的灵活度；换取可扩展的人力模型。
- **可逆性**：契约测试与 CODEOWNERS 是纯增量、可关；per-app 库策略若过重可退回共享库 + 强约定。
- **前置依赖**：ADR-035 的 DATA-CATALOG 是此 ADR 的支撑；Phase 3 实施。

## 执行结果（2026-12-31 · 决策 1 已落地并门禁化）

> **纠正一处此前的判断**：2026-12-31 之前的账本把「跨 app 契约测试」记为「待试点」。实测该结论**不准确** —— 契约测试基建（`backend/src/shared/testing/api_contract.py`）与**22 个 app 的 `tests/test_api_contract.py` 早已存在**（含本批改动过的 market_insight / strategies）。真正缺的不是「试点」，而是**防止将来新增 app 漏写的机制**。

### 实测（2026-12-31）

| 项 | 数值 |
| --- | --- |
| app 总数 | 27（`backend/src/apps/*`） |
| 有装配路由的 app | 22（manifest `routers` 非空且 `api/` 下确有 `APIRouter`） |
| 已有契约测试 | **22 / 22（100%）** |
| 不需要契约 | 5（`backend` / `backtrader_engine` / `business_crawler` / `industry_news_crawler` / `data` —— manifest 声明无路由或 kind=worker） |

### 本批落地：覆盖门禁化

新增 `backend/scripts/contract_coverage_gate.py` 并接入 `.husky/pre-commit`： **凡 manifest 声明了路由、且 `api/` 下确有 `APIRouter` 的 app，都必须有 `tests/test_api_contract.py`**，缺失即阻断（新增即红）。

- 首版实现用正则只匹配内联 `routers: []`，把 27 个 app 全判成「无路由」→ **门禁假绿**；改为 YAML 解析（块状列表同样支持）后输出正确的 22/22。
- 该门禁与 `check_architecture.py --gate`（分层门禁）同一模式：只卡新增缺口，不因存量红。

### 决策 2/3/4 的状态

| 决策 | 状态 | 说明 |
| --- | --- | --- |
| 1. 跨 app 契约测试 | ✅ 已落地并门禁化 | 覆盖 22/22；门禁防止新增 app 漏写 |
| 2. CODEOWNERS + 评审门 | 🟡 部分 | `CODEOWNERS` 存在且已修正失效路径（删不存在的 `beef_crawler`）；但「评审门」本身依赖远端 PR 流程（本仓库有 `origin`，尚无强制 required check 接线） |
| 3. 每 app 部署/开发单元 | ⬜ 未做 | 连接模型已支持 per-db，但每 app 独立 dev 库的操作流程未落地 |
| 4. DATA-CATALOG 显式写权限 | ✅ 已具备 | `data/db_catalog.json` 已含 owner/读写模式/温冷分级（本批实测：41 库 / 484 表 / 8.29M 行） |

→ ADR-049 状态仍为 `Proposed`：决策 3 未落地，且决策 2 的「评审门」还需远端 CI 接线。
