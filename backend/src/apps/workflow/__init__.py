"""工作流编排引擎（执行器 + 节点注册表 + 插件节点）。

此模块是流程编排域：核心是 infrastructure/engine 下的执行器与节点注册表，
以及 infrastructure/nodes 下约 30 个插件节点（backtest/factor/ml 等），
业务逻辑即节点实现，天然不是 CQRS 四层结构。
"""

__architecture_pattern__ = "engine"
