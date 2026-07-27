"""
测试 backend.src.apps.workflow.infrastructure.engine.work_node_registry — 工作节点注册装饰器
"""

from __future__ import annotations

import pytest

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import ALL_WORK_NODES, work_node


class TestWorkNodeDecorator:
    @pytest.fixture(autouse=True)
    def _clear_registry(self):
        keys_before = list(ALL_WORK_NODES.keys())
        yield
        for key in list(ALL_WORK_NODES.keys()):
            if key not in keys_before:
                del ALL_WORK_NODES[key]

    def test_decorator_registers_node_class(self):
        @work_node("测试节点", group="测试分组", order=1, type="test", box_color="blue")
        class TestNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        assert "TestNode" in ALL_WORK_NODES
        assert ALL_WORK_NODES["TestNode"] is TestNode

    def test_decorator_sets_display_name(self):
        @work_node("显示名称", group="自定义节点")
        class CustomNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        assert CustomNode.__work_node_display_name__ == "显示名称"
        assert CustomNode.__work_node_name__ == "CustomNode"

    def test_decorator_default_group(self):
        @work_node("默认分组节点")
        class DefaultGroupNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        assert DefaultGroupNode.__work_node_group__ == "自定义节点"

    def test_decorator_default_order(self):
        @work_node("排序节点")
        class OrderNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        assert OrderNode.__work_node_order__ == 1

    def test_decorator_default_color(self):
        @work_node("颜色节点")
        class ColorNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        assert ColorNode.__work_node_box_color__ == "black"

    def test_decorator_custom_color(self):
        @work_node("红色节点", box_color="red")
        class RedNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        assert RedNode.__work_node_box_color__ == "red"

    def test_decorator_empty_name_uses_class_name(self):
        @work_node("")
        class EmptyNameNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        assert EmptyNameNode.__work_node_display_name__ == "EmptyNameNode"

    def test_decorator_rejects_non_base_work_node(self):
        with pytest.raises(TypeError, match="must inherit from BaseWorkNode"):

            @work_node("非法节点")
            class NotAWorkNode:
                pass

    def test_decorator_group_with_slash(self):
        @work_node("子目录节点", group="数据输入/文件")
        class SubDirNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        assert SubDirNode.__work_node_group__ == "数据输入/文件"

    def test_decorator_type_field(self):
        @work_node("类型节点", type="data_input")
        class TypeNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        assert TypeNode.__work_node_type__ == "data_input"

    def test_multiple_registrations(self):
        @work_node("A节点")
        class NodeA(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        @work_node("B节点")
        class NodeB(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        assert "NodeA" in ALL_WORK_NODES
        assert "NodeB" in ALL_WORK_NODES
        assert ALL_WORK_NODES["NodeA"] is NodeA
        assert ALL_WORK_NODES["NodeB"] is NodeB


class TestALLWorkNodesGlobal:
    def test_registry_is_dict(self):
        assert isinstance(ALL_WORK_NODES, dict)
