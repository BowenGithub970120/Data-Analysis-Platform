"""工作流编排引擎（执行器 + 节点注册表 + 插件节点）。

此模块是流程编排域：核心是 infrastructure/engine 下的执行器与节点注册表，
以及 infrastructure/nodes 下约 30 个插件节点（backtest/factor/ml 等），
业务逻辑即节点实现，天然不是 CQRS 四层结构。
"""

__architecture_pattern__ = "engine"

# 路由位置说明（ADR-002 legacy 冻结）：workflow 的 HTTP 路由保留在
# backend/routers/quant/workflow_router.py 与 node_registry_router.py，
# 未收编到 apps/workflow/api/。legacy 路由已冻结（仅允许 Bug 修复），
# 此处正式接受该位置，暂不迁移。
