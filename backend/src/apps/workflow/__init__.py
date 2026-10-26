"""工作流编排引擎（执行器 + 节点注册表 + 插件节点）。

此模块是流程编排域：核心是 infrastructure/engine 下的执行器与节点注册表，
以及 infrastructure/nodes 下约 30 个插件节点（backtest/factor/ml 等），
业务逻辑即节点实现，天然不是 CQRS 四层结构。
"""

__architecture_pattern__ = "engine"

# 路由位置说明（ADR-002 legacy 冻结）：workflow 的 HTTP 路由**已随 ADR-032 迁入**
# backend/src/apps/workflow/api/（workflow_router.py），legacy backend/routers/quant/
# 已于 2026-09-22 归档至桌面备份。本说明此前仍指向 legacy 路径，属陈旧描述。
#
# 节点装配（ADR-055）：内置节点由 infrastructure/nodes/__init__.py 显式 import 注册；
# 注册表为空将在装配期 raise（宁可启动失败，也不要功能静默消失）。
