"""workflow 节点与执行引擎测试

覆盖以下组件：
- BaseWorkNode 基类（LoggerWrapper、抽象方法、类属性）
- @work_node 装饰器与 ALL_WORK_NODES 注册表
- 各节点的 run() 执行逻辑（MergeLists、MergeToList、FormulaControl、CodeControl、
  ReadCSVNode、SaveCSVNode）
- @ui 装饰器的 JSON Schema 元数据注入
- data_passthrough 模块的序列化/反序列化
- WorkflowExecutor 的校验、取消、错误翻译
- translate_error 异常翻译函数

所有外部依赖（pd.read_csv、DataFrame.to_csv、get_sync_session）均通过 mock 替代。
"""

from __future__ import annotations

import json
import logging
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
from pydantic import BaseModel

from backend.src.apps.workflow.infrastructure.engine.base_node import (
    BaseWorkNode,
    NodeTimeoutError,
)
from backend.src.apps.workflow.infrastructure.engine.data_passthrough import (
    deserialize_input,
    serialize_output,
)
from backend.src.apps.workflow.infrastructure.engine.executor import (
    WorkflowCancelledError,
    WorkflowExecutor,
    translate_error,
)
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import (
    ALL_WORK_NODES,
    work_node,
)
from backend.src.apps.workflow.infrastructure.nodes.code_node import (
    CodeControl,
    CodeInputModel,
    CodeOutputModel,
)
from backend.src.apps.workflow.infrastructure.nodes.formula_node import (
    FormulaControl,
    FormulaInputModel,
    FormulaOutputModel,
)
from backend.src.apps.workflow.infrastructure.nodes.merge_lists import (
    MergeLists,
    MergeListsInputModel,
    MergeListsOutputModel,
)
from backend.src.apps.workflow.infrastructure.nodes.merge_to_list import (
    MergeToList,
    MergeToListInputModel,
    MergeToListOutputModel,
)
from backend.src.apps.workflow.infrastructure.nodes.read_csv_node import (
    ReadCSVInput,
    ReadCSVNode,
    ReadCSVOutput,
)
from backend.src.apps.workflow.infrastructure.nodes.save_csv_node import (
    SaveCSVInput,
    SaveCSVNode,
    SaveCSVOutput,
)

# ── BaseWorkNode 基类 ─────────────────────────────────────────────────────────


class TestBaseWorkNode:
    """BaseWorkNode 抽象基类测试"""

    def test_cannot_instantiate_abstract_class(self):
        """BaseWorkNode 是抽象类，不能直接实例化。"""
        with pytest.raises(TypeError):
            BaseWorkNode()  # type: ignore[abstract]

    def test_timeout_default_value(self):
        """默认超时应为 300 秒。"""
        assert BaseWorkNode.timeout == 300

    def test_logger_wrapper_methods_exist(self):
        """LoggerWrapper 应提供标准日志方法。"""
        wrapper = BaseWorkNode.LoggerWrapper(logging.getLogger("test"))
        for method in ("debug", "info", "warning", "warn", "error", "critical", "fatal"):
            assert hasattr(wrapper, method)
            assert callable(getattr(wrapper, method))

    def test_logger_wrapper_delegates_to_logger(self, caplog):
        """LoggerWrapper 应将日志代理到底层 logger。"""
        test_logger = logging.getLogger("test_node_logger")
        wrapper = BaseWorkNode.LoggerWrapper(test_logger)
        with caplog.at_level(logging.INFO, logger="test_node_logger"):
            wrapper.info("测试消息", extra_field="value")
        assert any("测试消息" in record.message for record in caplog.records)

    def test_logger_wrapper_warn_alias(self, caplog):
        """warn 方法应与 warning 产生相同的日志效果。"""
        test_logger = logging.getLogger("test_warn_alias")
        wrapper = BaseWorkNode.LoggerWrapper(test_logger)
        with caplog.at_level(logging.WARNING, logger="test_warn_alias"):
            wrapper.warn("警告消息")
        assert any("警告消息" in r.message for r in caplog.records)
        assert any(r.levelno == logging.WARNING for r in caplog.records)

    def test_logger_wrapper_fatal_alias(self, caplog):
        """fatal 方法应与 critical 产生相同的日志效果。"""
        test_logger = logging.getLogger("test_fatal_alias")
        wrapper = BaseWorkNode.LoggerWrapper(test_logger)
        with caplog.at_level(logging.CRITICAL, logger="test_fatal_alias"):
            wrapper.fatal("严重消息")
        assert any("严重消息" in r.message for r in caplog.records)
        assert any(r.levelno == logging.CRITICAL for r in caplog.records)

    def test_node_timeout_error_is_exception(self):
        """NodeTimeoutError 应继承 Exception。"""
        assert issubclass(NodeTimeoutError, Exception)

    def test_set_short_description(self):
        """set_short_description 应设置类属性。"""

        @work_node(name="TestNode", group="test")
        class _TestNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        _TestNode.set_short_description("<p>简短描述</p>")
        assert _TestNode.__short_description__ == "<p>简短描述</p>"

    def test_set_long_description(self):
        """set_long_description 应设置类属性并 strip 空白。"""

        @work_node(name="TestNode2", group="test")
        class _TestNode2(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        _TestNode2.set_long_description("  <p>详细描述</p>  ")
        assert _TestNode2.__long_description__ == "<p>详细描述</p>"

    def test_log_info_convenience_method(self, caplog):
        """log_info 便捷方法应记录 INFO 级别日志。"""

        @work_node(name="LogTestNode", group="test")
        class _LogTestNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                self.log_info("info message")
                return None

        node = _LogTestNode()
        with caplog.at_level(logging.INFO):
            node.log_info("测试 info")
        assert any("测试 info" in r.message for r in caplog.records)

    def test_log_error_convenience_method(self, caplog):
        """log_error 便捷方法应记录 ERROR 级别日志。"""

        @work_node(name="LogErrNode", group="test")
        class _LogErrNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        node = _LogErrNode()
        with caplog.at_level(logging.ERROR):
            node.log_error("测试 error")
        assert any("测试 error" in r.message for r in caplog.records)


# ── @work_node 装饰器与注册表 ─────────────────────────────────────────────────


class TestWorkNodeRegistry:
    """@work_node 装饰器与 ALL_WORK_NODES 注册表测试"""

    def test_decorator_sets_class_attributes(self):
        """装饰器应设置 __work_node_* 类属性。"""

        @work_node(name="自定义名称", group="测试组", type="custom", box_color="red")
        class _AttrTestNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        assert _AttrTestNode.__work_node_name__ == "_AttrTestNode"
        assert _AttrTestNode.__work_node_display_name__ == "自定义名称"
        assert _AttrTestNode.__work_node_group__ == "测试组"
        assert _AttrTestNode.__work_node_type__ == "custom"
        assert _AttrTestNode.__work_node_box_color__ == "red"

    def test_decorator_default_values(self):
        """装饰器参数应有默认值。"""

        @work_node(name="DefaultNode")
        class _DefaultTestNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        assert _DefaultTestNode.__work_node_group__ == "自定义节点"
        assert _DefaultTestNode.__work_node_type__ == "general"
        assert _DefaultTestNode.__work_node_box_color__ == "black"

    def test_decorator_registers_in_all_work_nodes(self):
        """装饰器应将节点注册到 ALL_WORK_NODES。"""

        @work_node(name="RegTestNode")
        class _RegTestNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        assert "_RegTestNode" in ALL_WORK_NODES
        assert ALL_WORK_NODES["_RegTestNode"] is _RegTestNode

    def test_decorator_rejects_non_baseworknode(self):
        """装饰器应拒绝非 BaseWorkNode 子类。"""
        with pytest.raises(TypeError, match="must inherit from BaseWorkNode"):

            @work_node(name="BadNode")
            class _BadNode:  # 不继承 BaseWorkNode
                pass

    def test_known_nodes_registered(self):
        """已知节点应已注册到 ALL_WORK_NODES。"""
        for node_name in ("MergeLists", "MergeToList", "FormulaControl", "CodeControl", "ReadCSVNode", "SaveCSVNode"):
            assert node_name in ALL_WORK_NODES, f"{node_name} 未注册"


# ── MergeLists 节点执行 ──────────────────────────────────────────────────────


class TestMergeListsNode:
    """MergeLists 节点 run() 执行测试"""

    def test_input_output_model(self):
        """input_model / output_model 应返回正确类型。"""
        assert MergeLists.input_model() is MergeListsInputModel
        assert MergeLists.output_model() is MergeListsOutputModel

    def test_run_merges_all_lists(self):
        """run() 应合并 list1-list5 为一个列表。"""
        node = MergeLists()
        inp = MergeListsInputModel(list1=[1, 2], list2=[3], list3=[4, 5], list4=[], list5=[])
        result = node.run(inp)
        assert isinstance(result, MergeListsOutputModel)
        assert result.result == [1, 2, 3, 4, 5]

    def test_run_all_empty(self):
        """所有列表为空时应返回空列表。"""
        node = MergeLists()
        result = node.run(MergeListsInputModel())
        assert result.result == []

    def test_run_single_list(self):
        """只有 list1 有值时应只返回 list1 的内容。"""
        node = MergeLists()
        result = node.run(MergeListsInputModel(list1=["a", "b", "c"]))
        assert result.result == ["a", "b", "c"]

    def test_run_mixed_types(self):
        """支持混合类型的列表合并。"""
        node = MergeLists()
        result = node.run(MergeListsInputModel(list1=[1, "a"], list2=[True, None]))
        assert result.result == [1, "a", True, None]


# ── MergeToList 节点执行 ─────────────────────────────────────────────────────


class TestMergeToListNode:
    """MergeToList 节点 run() 执行测试"""

    def test_input_output_model(self):
        assert MergeToList.input_model() is MergeToListInputModel
        assert MergeToList.output_model() is MergeToListOutputModel

    def test_run_collects_non_none_elements(self):
        """run() 应收集所有非 None 的 element。"""
        node = MergeToList()
        inp = MergeToListInputModel(element1="foo", element3=42, element5=True)
        result = node.run(inp)
        assert result.result == ["foo", 42, True]

    def test_run_all_none(self):
        """所有 element 为 None 时应返回空列表。"""
        node = MergeToList()
        result = node.run(MergeToListInputModel())
        assert result.result == []

    def test_run_all_elements(self):
        """10 个 element 全部有值时应全部收集。"""
        node = MergeToList()
        inp = MergeToListInputModel(**{f"element{i}": i for i in range(1, 11)})
        result = node.run(inp)
        assert result.result == list(range(1, 11))


# ── FormulaControl 节点执行 ──────────────────────────────────────────────────


class TestFormulaControlNode:
    """FormulaControl 节点 run() 执行测试"""

    def test_input_output_model(self):
        assert FormulaControl.input_model() is FormulaInputModel
        assert FormulaControl.output_model() is FormulaOutputModel

    def test_run_passthrough(self):
        """run() 应将输入公式原样传递到输出。"""
        node = FormulaControl()
        inp = FormulaInputModel(formulas="close / open")
        result = node.run(inp)
        assert isinstance(result, FormulaOutputModel)
        assert result.formulas == "close / open"

    def test_run_empty_formula(self):
        """空公式应原样传递。"""
        node = FormulaControl()
        result = node.run(FormulaInputModel())
        assert result.formulas == ""


# ── CodeControl 节点执行 ─────────────────────────────────────────────────────


class TestCodeControlNode:
    """CodeControl 节点 run() 执行测试"""

    def test_input_output_model(self):
        assert CodeControl.input_model() is CodeInputModel
        assert CodeControl.output_model() is CodeOutputModel

    def test_run_passthrough(self):
        """run() 应将输入代码原样传递到输出。"""
        node = CodeControl()
        inp = CodeInputModel(code="print('hello')")
        result = node.run(inp)
        assert isinstance(result, CodeOutputModel)
        assert result.code == "print('hello')"

    def test_run_empty_code(self):
        """空代码应原样传递。"""
        node = CodeControl()
        result = node.run(CodeInputModel())
        assert result.code == ""


# ── ReadCSVNode 节点执行（mock pd.read_csv）──────────────────────────────────


class TestReadCSVNode:
    """ReadCSVNode 节点 run() 执行测试（mock pandas）"""

    def test_input_output_model(self):
        assert ReadCSVNode.input_model() is ReadCSVInput
        assert ReadCSVNode.output_model() is ReadCSVOutput

    @patch("backend.src.apps.workflow.infrastructure.nodes.read_csv_node.pd.read_csv")
    def test_run_reads_csv(self, mock_read_csv):
        """run() 应调用 pd.read_csv 并返回 DataFrame。"""
        expected_df = pd.DataFrame({"a": [1, 2], "b": [3, 4]})
        mock_read_csv.return_value = expected_df

        node = ReadCSVNode()
        inp = ReadCSVInput(file_path="/tmp/test.csv")
        result = node.run(inp)

        assert isinstance(result, ReadCSVOutput)
        assert result.data is expected_df
        mock_read_csv.assert_called_once_with("/tmp/test.csv", encoding="utf-8", sep=",", header=0)

    @patch("backend.src.apps.workflow.infrastructure.nodes.read_csv_node.pd.read_csv")
    def test_run_custom_options(self, mock_read_csv):
        """run() 应传递自定义编码、分隔符、header 参数。"""
        mock_read_csv.return_value = pd.DataFrame()
        node = ReadCSVNode()
        inp = ReadCSVInput(file_path="/tmp/data.csv", encoding="gbk", sep=";", header=None)
        node.run(inp)

        mock_read_csv.assert_called_once_with("/tmp/data.csv", encoding="gbk", sep=";", header=None)

    @patch("backend.src.apps.workflow.infrastructure.nodes.read_csv_node.pd.read_csv")
    def test_run_file_not_found_raises(self, mock_read_csv):
        """文件不存在时 pd.read_csv 抛出 FileNotFoundError 应向上传播。"""
        mock_read_csv.side_effect = FileNotFoundError("File not found")
        node = ReadCSVNode()
        with pytest.raises(FileNotFoundError):
            node.run(ReadCSVInput(file_path="/nonexistent.csv"))


# ── SaveCSVNode 节点执行（mock DataFrame.to_csv）─────────────────────────────


class TestSaveCSVNode:
    """SaveCSVNode 节点 run() 执行测试（mock DataFrame.to_csv）"""

    def test_input_output_model(self):
        assert SaveCSVNode.input_model() is SaveCSVInput
        assert SaveCSVNode.output_model() is SaveCSVOutput

    def test_run_saves_csv(self):
        """run() 应调用 DataFrame.to_csv 并返回 success=True。"""
        df = MagicMock(spec=pd.DataFrame)
        node = SaveCSVNode()
        inp = SaveCSVInput(data=df, file_path="/tmp/out.csv")
        result = node.run(inp)

        assert isinstance(result, SaveCSVOutput)
        assert result.success is True
        assert result.file_path == "/tmp/out.csv"
        df.to_csv.assert_called_once_with("/tmp/out.csv", encoding="utf-8", sep=",", index=False)

    def test_run_custom_options(self):
        """run() 应传递自定义 encoding、sep、index 参数。"""
        df = MagicMock(spec=pd.DataFrame)
        node = SaveCSVNode()
        inp = SaveCSVInput(data=df, file_path="/tmp/out.csv", encoding="gbk", sep=";", index=True)
        node.run(inp)

        df.to_csv.assert_called_once_with("/tmp/out.csv", encoding="gbk", sep=";", index=True)

    def test_run_to_csv_failure_propagates(self):
        """to_csv 抛出异常时应向上传播。"""
        df = MagicMock(spec=pd.DataFrame)
        df.to_csv.side_effect = PermissionError("Permission denied")
        node = SaveCSVNode()
        with pytest.raises(PermissionError):
            node.run(SaveCSVInput(data=df, file_path="/readonly/out.csv"))


# ── @ui 装饰器 ────────────────────────────────────────────────────────────────


class TestUIDecorator:
    """@ui 装饰器 JSON Schema 元数据注入测试"""

    def test_ui_injects_metadata_into_schema(self):
        """@ui 应在 model_json_schema() 输出中注入 ui 属性。"""

        @ui(code={"widget": "monaco", "language": "python"})
        class _UITestModel(BaseModel):
            code: str = ""

        schema = _UITestModel.model_json_schema()
        assert "code" in schema["properties"]
        assert schema["properties"]["code"]["ui"]["widget"] == "monaco"
        assert schema["properties"]["code"]["ui"]["language"] == "python"

    def test_ui_no_properties_key_no_crash(self):
        """当 schema 没有 properties 时不应崩溃。"""

        @ui(nonexistent={"widget": "text"})
        class _UISafeModel(BaseModel):
            value: str = ""

        schema = _UISafeModel.model_json_schema()
        # 不抛异常即可
        assert "properties" in schema

    def test_ui_preserves_existing_schema(self):
        """@ui 不应破坏原有 schema 结构。"""

        @ui(name={"widget": "input"})
        class _UIPreserveModel(BaseModel):
            name: str = "default"

        schema = _UIPreserveModel.model_json_schema()
        assert schema["properties"]["name"]["type"] == "string"
        assert schema["properties"]["name"]["default"] == "default"
        assert schema["properties"]["name"]["ui"]["widget"] == "input"

    def test_ui_control_spec_to_dict(self):
        """UIControlSpec.to_dict() 应正确序列化。"""
        from backend.src.apps.workflow.infrastructure.engine.ui_control import UIControlSpec

        spec = UIControlSpec(
            widget="slider",
            min_value=0,
            max_value=100,
            step=1,
            placeholder="输入值",
            description="数值范围",
        )
        d = spec.to_dict()
        assert d["widget"] == "slider"
        assert d["min"] == 0
        assert d["max"] == 100
        assert d["step"] == 1
        assert d["placeholder"] == "输入值"
        assert d["description"] == "数值范围"

    def test_ui_control_spec_defaults(self):
        """UIControlSpec 默认 widget 应为 'input'。"""
        from backend.src.apps.workflow.infrastructure.engine.ui_control import UIControlSpec

        spec = UIControlSpec()
        d = spec.to_dict()
        assert d["widget"] == "input"
        assert "language" not in d
        assert "min" not in d


# ── data_passthrough 序列化/反序列化 ──────────────────────────────────────────


class TestDataPassthrough:
    """data_passthrough 模块序列化/反序列化测试"""

    def test_serialize_small_dict(self):
        """小数据 dict 应序列化为 JSON 类型。"""
        data = {"key": "value", "num": 42}
        payload = serialize_output(data, "run-1", "node-1")
        assert payload["type"] == "json"
        assert "data" in payload
        deserialized = json.loads(payload["data"])
        assert deserialized == data

    def test_serialize_small_list(self):
        """小数据 list 应序列化为 JSON 类型。"""
        data = [1, 2, 3]
        payload = serialize_output(data, "run-1", "node-1")
        assert payload["type"] == "json"
        assert json.loads(payload["data"]) == data

    def test_serialize_string(self):
        """字符串应序列化为 JSON 类型。"""
        payload = serialize_output("hello world", "run-1", "node-1")
        assert payload["type"] == "json"
        assert json.loads(payload["data"]) == "hello world"

    def test_serialize_number(self):
        """数字应序列化为 JSON 类型。"""
        payload = serialize_output(3.14, "run-1", "node-1")
        assert payload["type"] == "json"
        assert json.loads(payload["data"]) == 3.14

    def test_deserialize_json_payload(self):
        """JSON payload 应正确反序列化。"""
        original = {"a": 1, "b": [2, 3]}
        payload = serialize_output(original, "run-1", "node-1")
        result = deserialize_input(payload)
        assert result == original

    def test_deserialize_invalid_json_raises(self):
        """无效 JSON 字符串应抛出 ValueError。"""
        payload = {"type": "json", "data": "{invalid json}"}
        with pytest.raises(ValueError, match="JSON 反序列化失败"):
            deserialize_input(payload)

    def test_deserialize_missing_data_field_raises(self):
        """JSON payload 缺少 data 字段应抛出 ValueError。"""
        payload = {"type": "json"}
        with pytest.raises(ValueError, match="missing 'data' field"):
            deserialize_input(payload)

    def test_deserialize_unknown_type_raises(self):
        """未知 payload 类型应抛出 ValueError。"""
        payload = {"type": "xml", "data": "<root/>"}
        with pytest.raises(ValueError, match="Unknown payload type"):
            deserialize_input(payload)

    def test_deserialize_parquet_missing_path_raises(self):
        """Parquet payload 缺少 path 字段应抛出 ValueError。"""
        payload = {"type": "parquet"}
        with pytest.raises(ValueError, match="missing 'path' field"):
            deserialize_input(payload)

    def test_deserialize_parquet_file_not_found(self):
        """Parquet 文件不存在应抛出 FileNotFoundError。"""
        payload = {"type": "parquet", "path": "/nonexistent/file.parquet"}
        with pytest.raises(FileNotFoundError):
            deserialize_input(payload)

    def test_roundtrip_dict(self):
        """dict 序列化 → 反序列化应保持数据一致。"""
        original = {"name": "test", "values": [1, 2, 3], "nested": {"a": True}}
        payload = serialize_output(original, "run-1", "node-1")
        result = deserialize_input(payload)
        assert result == original

    def test_roundtrip_with_none_values(self):
        """包含 None 值的数据应正确往返。"""
        original = {"a": None, "b": 1, "c": "text"}
        payload = serialize_output(original, "run-1", "node-1")
        result = deserialize_input(payload)
        assert result == original


# ── translate_error 异常翻译 ─────────────────────────────────────────────────


class TestTranslateError:
    """translate_error 异常翻译函数测试"""

    def test_key_error_translation(self):
        """KeyError 应翻译为缺少字段提示。"""
        result = translate_error(KeyError("field_name"), "TestNode")
        assert "TestNode" in result
        assert "缺少必要字段" in result
        assert "field_name" in result

    def test_value_error_translation(self):
        """ValueError 应翻译为参数值无效提示。"""
        result = translate_error(ValueError("invalid value"), "TestNode")
        assert "TestNode" in result
        assert "参数值无效" in result

    def test_file_not_found_translation(self):
        """FileNotFoundError 应翻译为文件不存在提示。"""
        result = translate_error(FileNotFoundError("/tmp/missing.csv"), "ReadCSV")
        assert "ReadCSV" in result
        assert "数据文件不存在" in result

    def test_zero_division_translation(self):
        """ZeroDivisionError 应翻译为除零错误提示。"""
        result = translate_error(ZeroDivisionError(), "CalcNode")
        assert "CalcNode" in result
        assert "除零错误" in result

    def test_type_error_translation(self):
        """TypeError 应翻译为数据类型错误提示。"""
        result = translate_error(TypeError("bad type"), "NodeA")
        assert "NodeA" in result
        assert "数据类型错误" in result

    def test_index_error_translation(self):
        """IndexError 应翻译为索引越界提示。"""
        result = translate_error(IndexError("list index out of range"), "NodeB")
        assert "NodeB" in result
        assert "索引越界" in result

    def test_import_error_translation(self):
        """ImportError 应翻译为缺少依赖提示。"""
        result = translate_error(ImportError("missing_module"), "NodeC")
        assert "NodeC" in result
        assert "缺少必要依赖" in result

    def test_node_timeout_error_passthrough(self):
        """NodeTimeoutError 的消息应直接返回（已友好格式）。"""
        err = NodeTimeoutError("节点 X 执行超时（超过300秒）")
        result = translate_error(err, "NodeD")
        assert result == "节点 X 执行超时（超过300秒）"

    def test_workflow_cancelled_error_passthrough(self):
        """WorkflowCancelledError 的消息应直接返回。"""
        err = WorkflowCancelledError("工作流已被用户取消")
        result = translate_error(err, "NodeE")
        assert result == "工作流已被用户取消"

    def test_generic_exception_translation(self):
        """未知异常应翻译为通用执行出错提示。"""
        result = translate_error(RuntimeError("something broke"), "NodeF")
        assert "NodeF" in result
        assert "执行出错" in result
        assert "RuntimeError" in result

    def test_no_node_type_no_prefix(self):
        """未提供 node_type 时不应添加节点前缀。"""
        result = translate_error(ValueError("err"), "")
        assert not result.startswith("节点")


# ── WorkflowExecutor 取消机制 ────────────────────────────────────────────────


class TestWorkflowExecutorCancel:
    """WorkflowExecutor 取消机制测试"""

    def test_request_cancel_sets_flag(self):
        """request_cancel 应设置取消标志。"""
        test_run_id = "test-cancel-run-001"
        WorkflowExecutor._cancel_flags.pop(test_run_id, None)
        WorkflowExecutor.request_cancel(test_run_id)
        assert WorkflowExecutor.is_cancelled(test_run_id) is True

    def test_is_cancelled_not_set_returns_false(self):
        """未请求取消的 run_id 应返回 False。"""
        assert WorkflowExecutor.is_cancelled("nonexistent-run-id") is False

    def test_cancel_flag_is_independent_per_run(self):
        """不同 run_id 的取消标志应互相独立。"""
        run_a = "test-cancel-independent-a"
        run_b = "test-cancel-independent-b"
        WorkflowExecutor._cancel_flags.pop(run_a, None)
        WorkflowExecutor._cancel_flags.pop(run_b, None)

        WorkflowExecutor.request_cancel(run_a)
        assert WorkflowExecutor.is_cancelled(run_a) is True
        assert WorkflowExecutor.is_cancelled(run_b) is False

        # 清理
        WorkflowExecutor._cancel_flags.pop(run_a, None)

    def test_workflow_cancelled_error_is_exception(self):
        """WorkflowCancelledError 应继承 Exception。"""
        assert issubclass(WorkflowCancelledError, Exception)


# ── WorkflowExecutor.validate_workflow ───────────────────────────────────────


class TestWorkflowExecutorValidate:
    """WorkflowExecutor.validate_workflow 测试（mock get_sync_session）"""

    def _mock_session_context(self, workflow_orm=None):
        """构建 mock get_sync_session 上下文管理器。"""
        session = MagicMock()
        session.query.return_value.filter.return_value.first.return_value = workflow_orm

        from contextlib import contextmanager

        @contextmanager
        def _mock_cm():
            yield session

        return _mock_cm

    def test_validate_workflow_not_found(self):
        """工作流不存在时应返回 valid=False。"""
        executor = WorkflowExecutor()
        with (
            patch(
                "backend.src.apps.workflow.infrastructure.engine.executor.get_sync_session",
                self._mock_session_context(None),
            ),
            patch("backend.src.apps.workflow.infrastructure.engine.executor.load_all_nodes"),
        ):
            result = executor.validate_workflow("nonexistent", "user-001")

        assert result["valid"] is False
        assert "工作流不存在" in result["errors"]

    def test_validate_invalid_json(self):
        """graph_json 格式无效时应返回 valid=False。"""
        workflow_orm = MagicMock()
        workflow_orm.graph_json = "{invalid json"

        executor = WorkflowExecutor()
        with (
            patch(
                "backend.src.apps.workflow.infrastructure.engine.executor.get_sync_session",
                self._mock_session_context(workflow_orm),
            ),
            patch("backend.src.apps.workflow.infrastructure.engine.executor.load_all_nodes"),
        ):
            result = executor.validate_workflow("wf-001", "user-001")

        assert result["valid"] is False
        assert any("JSON" in e for e in result["errors"])

    def test_validate_empty_nodes(self):
        """没有节点的工作流应报错。"""
        workflow_orm = MagicMock()
        workflow_orm.graph_json = json.dumps({"nodes": [], "edges": []})

        executor = WorkflowExecutor()
        with (
            patch(
                "backend.src.apps.workflow.infrastructure.engine.executor.get_sync_session",
                self._mock_session_context(workflow_orm),
            ),
            patch("backend.src.apps.workflow.infrastructure.engine.executor.load_all_nodes"),
        ):
            result = executor.validate_workflow("wf-001", "user-001")

        assert result["valid"] is False
        assert any("没有任何节点" in e for e in result["errors"])

    def test_validate_cycle_detected(self):
        """存在环路的工作流应报错。"""
        workflow_orm = MagicMock()
        workflow_orm.graph_json = json.dumps(
            {
                "nodes": [
                    {"id": "n1", "type": "CodeControl", "data": {}},
                    {"id": "n2", "type": "CodeControl", "data": {}},
                ],
                "edges": [
                    {"source": "n1", "target": "n2"},
                    {"source": "n2", "target": "n1"},
                ],
            }
        )

        executor = WorkflowExecutor()
        with (
            patch(
                "backend.src.apps.workflow.infrastructure.engine.executor.get_sync_session",
                self._mock_session_context(workflow_orm),
            ),
            patch("backend.src.apps.workflow.infrastructure.engine.executor.load_all_nodes"),
        ):
            result = executor.validate_workflow("wf-001", "user-001")

        assert result["valid"] is False
        assert any("环路" in e for e in result["errors"])

    def test_validate_valid_workflow(self):
        """合法的工作流应返回 valid=True。"""
        workflow_orm = MagicMock()
        workflow_orm.graph_json = json.dumps(
            {
                "nodes": [
                    {"id": "n1", "type": "CodeControl", "data": {"code": "print(1)"}},
                ],
                "edges": [],
            }
        )

        executor = WorkflowExecutor()
        with (
            patch(
                "backend.src.apps.workflow.infrastructure.engine.executor.get_sync_session",
                self._mock_session_context(workflow_orm),
            ),
            patch("backend.src.apps.workflow.infrastructure.engine.executor.load_all_nodes"),
        ):
            result = executor.validate_workflow("wf-001", "user-001")

        assert result["valid"] is True
        assert len(result["errors"]) == 0

    def test_validate_unknown_node_type(self):
        """未知节点类型应报错。"""
        workflow_orm = MagicMock()
        workflow_orm.graph_json = json.dumps(
            {
                "nodes": [
                    {"id": "n1", "type": "NonExistentNodeType", "data": {}},
                ],
                "edges": [],
            }
        )

        executor = WorkflowExecutor()
        with (
            patch(
                "backend.src.apps.workflow.infrastructure.engine.executor.get_sync_session",
                self._mock_session_context(workflow_orm),
            ),
            patch("backend.src.apps.workflow.infrastructure.engine.executor.load_all_nodes"),
        ):
            result = executor.validate_workflow("wf-001", "user-001")

        assert result["valid"] is False
        assert any("未知类型" in e for e in result["errors"])

    def test_validate_graph_json_as_dict(self):
        """graph_json 已是 dict 类型时应直接使用。"""
        workflow_orm = MagicMock()
        workflow_orm.graph_json = {"nodes": [], "edges": []}

        executor = WorkflowExecutor()
        with (
            patch(
                "backend.src.apps.workflow.infrastructure.engine.executor.get_sync_session",
                self._mock_session_context(workflow_orm),
            ),
            patch("backend.src.apps.workflow.infrastructure.engine.executor.load_all_nodes"),
        ):
            result = executor.validate_workflow("wf-001", "user-001")

        assert result["valid"] is False  # 空节点列表
        assert any("没有任何节点" in e for e in result["errors"])

    def test_validate_graph_not_dict(self):
        """graph_json 解析后非 dict 时应报错。"""
        workflow_orm = MagicMock()
        workflow_orm.graph_json = json.dumps([1, 2, 3])  # list 而非 dict

        executor = WorkflowExecutor()
        with (
            patch(
                "backend.src.apps.workflow.infrastructure.engine.executor.get_sync_session",
                self._mock_session_context(workflow_orm),
            ),
            patch("backend.src.apps.workflow.infrastructure.engine.executor.load_all_nodes"),
        ):
            result = executor.validate_workflow("wf-001", "user-001")

        assert result["valid"] is False
        assert any("应为字典" in e for e in result["errors"])

    def test_validate_isolated_node_warning(self):
        """孤立节点应产生警告（而非错误）。"""
        workflow_orm = MagicMock()
        workflow_orm.graph_json = json.dumps(
            {
                "nodes": [
                    {"id": "n1", "type": "CodeControl", "data": {"code": "1"}},
                    {"id": "n2", "type": "CodeControl", "data": {"code": "2"}},
                ],
                "edges": [],
            }
        )

        executor = WorkflowExecutor()
        with (
            patch(
                "backend.src.apps.workflow.infrastructure.engine.executor.get_sync_session",
                self._mock_session_context(workflow_orm),
            ),
            patch("backend.src.apps.workflow.infrastructure.engine.executor.load_all_nodes"),
        ):
            result = executor.validate_workflow("wf-001", "user-001")

        assert len(result["warnings"]) > 0
        assert any("孤立" in w for w in result["warnings"])

    def test_validate_missing_required_field(self):
        """缺少必填参数（无入边连接）应报错。"""
        workflow_orm = MagicMock()
        # ReadCSVInput 的 file_path 是必填字段
        workflow_orm.graph_json = json.dumps(
            {
                "nodes": [
                    {"id": "n1", "type": "ReadCSVNode", "data": {}},
                ],
                "edges": [],
            }
        )

        executor = WorkflowExecutor()
        with (
            patch(
                "backend.src.apps.workflow.infrastructure.engine.executor.get_sync_session",
                self._mock_session_context(workflow_orm),
            ),
            patch("backend.src.apps.workflow.infrastructure.engine.executor.load_all_nodes"),
        ):
            result = executor.validate_workflow("wf-001", "user-001")

        assert result["valid"] is False
        assert any("file_path" in e for e in result["errors"])

    def test_validate_required_field_satisfied_by_incoming_edge(self):
        """必填字段由入边连接提供时不应报错。"""
        workflow_orm = MagicMock()
        workflow_orm.graph_json = json.dumps(
            {
                "nodes": [
                    {"id": "n1", "type": "CodeControl", "data": {"code": "x"}},
                    {"id": "n2", "type": "ReadCSVNode", "data": {}},
                ],
                "edges": [
                    {"source": "n1", "target": "n2", "sourcePort": "code", "targetPort": "file_path"},
                ],
            }
        )

        executor = WorkflowExecutor()
        with (
            patch(
                "backend.src.apps.workflow.infrastructure.engine.executor.get_sync_session",
                self._mock_session_context(workflow_orm),
            ),
            patch("backend.src.apps.workflow.infrastructure.engine.executor.load_all_nodes"),
        ):
            result = executor.validate_workflow("wf-001", "user-001")

        assert result["valid"] is True


# ── WorkflowExecutor._collect_input_data ─────────────────────────────────────


class TestCollectInputData:
    """WorkflowExecutor._collect_input_data 数据收集测试"""

    def test_collect_from_single_predecessor(self):
        """从前驱节点输出中收集数据。"""
        executor = WorkflowExecutor()
        node_cls = MagicMock()
        node_cls.input_model.return_value = None

        edges = [
            {"source": "n1", "target": "n2", "sourcePort": "output", "targetPort": "input"},
        ]
        node_outputs = {
            "n1": {"type": "json", "data": json.dumps({"output": "hello"})},
        }

        result = executor._collect_input_data("n2", edges, node_outputs, node_cls)
        assert result == {"input": "hello"}

    def test_collect_no_predecessor(self):
        """没有前驱节点时应返回空 dict。"""
        executor = WorkflowExecutor()
        node_cls = MagicMock()
        result = executor._collect_input_data("n1", [], {}, node_cls)
        assert result == {}

    def test_collect_missing_predecessor_output(self):
        """前驱节点输出缺失时应跳过（不崩溃）。"""
        executor = WorkflowExecutor()
        node_cls = MagicMock()
        node_cls.input_model.return_value = None

        edges = [
            {"source": "n_missing", "target": "n2", "sourcePort": "out", "targetPort": "in"},
        ]
        result = executor._collect_input_data("n2", edges, {}, node_cls)
        assert result == {}

    def test_collect_multiple_predecessors(self):
        """多个前驱节点应合并到同一个 dict。"""
        executor = WorkflowExecutor()
        node_cls = MagicMock()
        node_cls.input_model.return_value = None

        edges = [
            {"source": "n1", "target": "n3", "sourcePort": "a", "targetPort": "in_a"},
            {"source": "n2", "target": "n3", "sourcePort": "b", "targetPort": "in_b"},
        ]
        node_outputs = {
            "n1": {"type": "json", "data": json.dumps({"a": 1})},
            "n2": {"type": "json", "data": json.dumps({"b": 2})},
        }

        result = executor._collect_input_data("n3", edges, node_outputs, node_cls)
        assert result == {"in_a": 1, "in_b": 2}


# ── 节点集成：完整执行链路 ───────────────────────────────────────────────────


class TestNodeIntegration:
    """节点集成测试：模拟执行器中节点的实例化和调用"""

    def test_node_can_be_instantiated(self):
        """所有已注册的简单节点应可被实例化。"""
        for node_name in ("MergeLists", "MergeToList", "FormulaControl", "CodeControl", "ReadCSVNode", "SaveCSVNode"):
            node_cls = ALL_WORK_NODES[node_name]
            instance = node_cls()
            assert isinstance(instance, BaseWorkNode)

    def test_merge_to_list_in_executor_style(self):
        """模拟执行器风格调用 MergeToList。"""
        node_cls = ALL_WORK_NODES["MergeToList"]
        input_cls = node_cls.input_model()
        input_instance = input_cls(element1="data1", element2="data2", element3=42)

        node_instance = node_cls()
        output = node_instance.run(input_instance)

        assert output is not None
        output_dict = output.model_dump()
        assert output_dict["result"] == ["data1", "data2", 42]

    def test_code_control_in_executor_style(self):
        """模拟执行器风格调用 CodeControl。"""
        node_cls = ALL_WORK_NODES["CodeControl"]
        input_cls = node_cls.input_model()
        input_instance = input_cls(code="result = 1 + 2")

        node_instance = node_cls()
        output = node_instance.run(input_instance)

        assert output is not None
        assert output.model_dump()["code"] == "result = 1 + 2"

    def test_node_output_serializes_via_model_dump(self):
        """节点输出应能通过 model_dump() 序列化。"""
        node = MergeLists()
        result = node.run(MergeListsInputModel(list1=[1], list2=[2]))
        dumped = result.model_dump()
        assert dumped == {"result": [1, 2]}

    def test_node_output_serializes_to_json(self):
        """节点输出应能通过 model_dump_json() 序列化为 JSON 字符串。"""
        node = CodeControl()
        result = node.run(CodeInputModel(code="test"))
        json_str = result.model_dump_json()
        assert json.loads(json_str)["code"] == "test"
