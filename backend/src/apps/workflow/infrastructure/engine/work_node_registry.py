"""
@work_node 装饰器 + ALL_WORK_NODES 注册表
==========================================

移植自 panda_plugins.base.work_node_registery.py
改动：
  - 修改 import 路径：panda_plugins.base.base_work_node → backend.src.apps.workflow.infrastructure.engine.base_node
"""

import builtins
from collections.abc import Callable
from typing import Literal

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode

# 全局注册表：节点类名 → 节点类
ALL_WORK_NODES: dict[str, type[BaseWorkNode]] = {}


def work_node(
    name: str | None,
    group: str | None = "自定义节点",
    order: int | None = 1,
    type: str | None = "general",
    box_color: Literal["red", "brown", "green", "blue", "cyan", "purple", "yellow", "black"] | None = "black",
) -> Callable[[type[BaseWorkNode]], type[BaseWorkNode]]:
    """工作节点注册装饰器

    使用 @work_node() 注册工作节点。

    Args:
        name: 节点显示名称，空字符串时使用类名
        group: 节点分组，支持 "/" 分隔多级目录结构
        order: 节点排序（已废弃）
        type: 节点类型
        box_color: 节点颜色

    Returns:
        类装饰器函数

    Example::

        @work_node("CSV读取", group="数据输入/文件")
        class ReadCsvNode(BaseWorkNode):
            ...
    """

    def decorator(cls: builtins.type[BaseWorkNode]) -> builtins.type[BaseWorkNode]:
        # 防御性检查类型
        if not issubclass(cls, BaseWorkNode):
            raise TypeError(f"Node {cls.__name__} must inherit from BaseWorkNode")

        # 如果 name 为空，则使用类名作为 name
        nonlocal name
        if name == "":
            name = cls.__name__

        # 设置类属性
        cls.__work_node_name__ = cls.__name__
        cls.__work_node_display_name__ = name
        cls.__work_node_group__ = group
        cls.__work_node_order__ = order
        cls.__work_node_type__ = type
        cls.__work_node_box_color__ = box_color

        ALL_WORK_NODES[cls.__name__] = cls
        return cls

    return decorator
