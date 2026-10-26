# ADR-055: workflow 节点注册表装配契约（生产运行时必须非空）

## Status

**Accepted**（2026-10-26 owner 批准并执行；实现见 Q-P0.5）

> **与既有规划的关系**：本 ADR 是《quant_analysis 架构审计 v2》P0-1 的决策化。审计同时证伪了 ADR-054 决策(b) 中"workflow 30 节点是真实生产能力"这一前提——代码在，但能力没接线。

## Context

`GET /api/v1/workflow/nodes` 在**完整装配的生产 app** 上返回 `{"code":0,"data":[],"message":"ok"}`（HTTP 200，节点数 0）。证据链：

1. `ALL_WORK_NODES` 恒空：直接 import `work_node_registry` 或 import `workflow.api.workflow_router` 后均为 0。
2. 无人 import 节点模块：`infrastructure/nodes/__init__.py` 只有 docstring；36 个节点实现（≈4,780 行）无任何生产模块 import。
3. 加载器指向不存在目录：`engine/node_loader.py:22` `_WORK_NODES_REL = "backend/modules/work_nodes"`（真实目录是 `backend/src/apps/workflow/infrastructure/nodes/`）；`:39-42` 目录不存在时 **warning + 建空目录 + return**（空操作，无异常）。
4. `workflow_service.py:23` 只 import 空容器与失效 loader。
5. 后果：41 节点/4,780 行不可达；前端画布 `listNodeTypes()` 得 `[]`；存量 4 个工作流（`quant_workflow` 表）校验必失败（`executor.py:266` 未知类型）；执行期更糟——`executor.py:541-543` 对未知类型是 **warning + 跳过**，工作流可"成功完成"却什么都没做。
6. 契约测试为何没抓到：只断言信封键与路由基线，**不看节点数** → 200 + 空数组照样绿。

## Decision

1. **注册路径唯一化（二选一，不并存）**：
   - 方案 A（推荐）：`infrastructure/nodes/__init__.py` 显式 import 全部节点模块，装配期一次性触发 `@work_node` 装饰器注册；
   - 方案 B：修正 `node_loader._WORK_NODES_REL` 指向真实目录并让其真正扫描。两套并存会造成"有时 36 个有时 0 个"的不确定性，不采纳。
2. **加载器失败必须显式**：`node_loader` 在扫描目录不存在或扫描结果为 0 时 **raise**（禁止 warning + 建空目录 + 静默 return）。注册表为空是一种功能级断裂，必须在启动期炸出来，而不是运行期让人对着空画布发呆。
3. **契约测试加数量断言**：`workflow/tests/test_api_contract.py` 新增断言 `GET /api/v1/workflow/nodes` 返回节点数 **≥ 30**（当前实现 36），防止回归再次静默。
4. **节点目录与数量口径统一**：以 `infrastructure/nodes/` 为唯一事实源，任何文档/注释（含 `workflow/__init__.py` 自述"HTTP 路由保留在 backend/routers/quant/"的**陈旧说明**）同步更正。
5. **节点契约不放松**：`validate_workflow` 的未知类型必须保持**报错**（不得与执行期"跳过"不一致）；执行期遇未知类型应**中止**而非跳过（现状"跳过 + 成功"是错误语义，单独在 Q-P1 处理）。

## Consequences

- **正面**：解锁 4,780 行既有实现；可视化编排从"不可用"变"可用"；启动期即暴露装配断裂；契约测试守住回归。
- **负面**：节点模块 import 期会引入其依赖（pandas/sklearn/lightgbm 等）→ 启动变慢、依赖面变大（需评估是否改为惰性注册 + 显式清单）；存量 4 个工作流"复活"后可能暴露新的数据问题（它们从未真正跑过）。
- **可逆性**：纯装配层改动，git revert 即回；无数据面。
- **不做**：不改节点业务逻辑、不重写 36 个节点、不动节点协议。

## 执行结果（2026-10-26，Q-P0.5）

| 动作 | 落点 |
| --- | --- |
| 显式导入全部内置节点模块（单一注册路径） | `backend/src/apps/workflow/infrastructure/nodes/__init__.py` |
| 装配期自检：注册表为空即启动失败 | `workflow_service.py`（`ensure_nodes_registered()`） |
| 动态 loader 扫描目录不存在时**不再建空目录静默 return** | `infrastructure/engine/node_loader.py` |
| 契约测试锁**节点数下限**（≥30），不再只看信封 | `workflow/tests/test_api_contract.py::test_nodes_registry_not_empty` |

**实证**：修复前 `GET /api/v1/workflow/nodes` → 200 + `data: []`；修复后返回 **31~33** 个节点（5 个 ML 节点因本机缺 torch/lightgbm、TF DLL 损坏而加载失败，已在节点模块清单中登记）。

**门禁形态**：契约测试必须断言**数量下限**。只看信封的契约测试会让"注册表恒空"这类断裂静默通过——这与 B08a「门禁在跑≠有覆盖」是同款教训。
