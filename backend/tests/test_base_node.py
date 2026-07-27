"""
测试 backend.src.apps.workflow.infrastructure.engine.base_node — 工作节点基类
"""

from __future__ import annotations

import logging
from unittest.mock import MagicMock

import pytest
from pydantic import BaseModel

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode, NodeTimeoutError

LoggerWrapper = BaseWorkNode.LoggerWrapper


class TestNodeTimeoutError:
    def test_is_exception(self):
        err = NodeTimeoutError("节点超时")
        assert isinstance(err, Exception)
        assert str(err) == "节点超时"

    def test_can_be_raised(self):
        with pytest.raises(NodeTimeoutError):
            raise NodeTimeoutError("超时了")


class TestLoggerWrapper:
    @pytest.fixture
    def mock_logger(self):
        return MagicMock(spec=logging.Logger)

    @pytest.fixture
    def wrapper(self, mock_logger):
        return LoggerWrapper(mock_logger)

    def test_debug(self, wrapper, mock_logger):
        wrapper.debug("debug msg", key="val")
        mock_logger.debug.assert_called_once()

    def test_info(self, wrapper, mock_logger):
        wrapper.info("info msg")
        mock_logger.info.assert_called_once()

    def test_warning(self, wrapper, mock_logger):
        wrapper.warning("warn msg", code=500)
        mock_logger.warning.assert_called_once()

    def test_warn_alias(self, wrapper, mock_logger):
        wrapper.warn("warn alias")
        mock_logger.warning.assert_called_once()

    def test_error(self, wrapper, mock_logger):
        wrapper.error("error msg")
        mock_logger.error.assert_called_once()

    def test_critical(self, wrapper, mock_logger):
        wrapper.critical("critical msg")
        mock_logger.critical.assert_called_once()

    def test_fatal_alias(self, wrapper, mock_logger):
        wrapper.fatal("fatal msg")
        mock_logger.critical.assert_called_once()

    def test_debug_no_kwargs(self, wrapper, mock_logger):
        wrapper.debug("just a message")
        mock_logger.debug.assert_called_once()

    def test_extra_info_included(self, wrapper, mock_logger):
        wrapper.info("msg with extra", user_id=123, action="test")
        call_args = mock_logger.info.call_args
        assert "extra" in call_args[1]
        assert call_args[1]["extra"]["extra_info"]["user_id"] == 123


class TestBaseWorkNode:
    def test_default_timeout(self):
        class TestNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        assert TestNode.timeout == 300

    def test_custom_timeout(self):
        class TestNode(BaseWorkNode):
            timeout = 60

            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        assert TestNode.timeout == 60

    def test_constructor_creates_logger(self):
        class TestNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        node = TestNode()
        assert node._sys_logger is not None
        assert node.logger is not None
        assert isinstance(node.logger, LoggerWrapper)

    def test_log_info_convenience(self):
        class TestNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        node = TestNode()
        node._sys_logger = MagicMock()
        node.logger = LoggerWrapper(node._sys_logger)
        node.log_info("processing", step=1)
        node._sys_logger.info.assert_called_once()

    def test_log_error_convenience(self):
        class TestNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        node = TestNode()
        node._sys_logger = MagicMock()
        node.logger = LoggerWrapper(node._sys_logger)
        node.log_error("failed", reason="timeout")
        node._sys_logger.error.assert_called_once()

    def test_set_short_description(self):
        class TestNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        TestNode.set_short_description("<p>简短描述</p>")
        assert TestNode.__short_description__ == "<p>简短描述</p>"

    def test_set_short_description_strips(self):
        class TestNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        TestNode.set_short_description("  <b>bold</b>  ")
        assert TestNode.__short_description__ == "<b>bold</b>"

    def test_set_long_description(self):
        class TestNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return None

            @classmethod
            def output_model(cls):
                return None

            def run(self, input):
                return None

        TestNode.set_long_description("<div>详细描述</div>")
        assert TestNode.__long_description__ == "<div>详细描述</div>"

    def test_with_pydantic_models(self):
        class InputModel(BaseModel):
            x: int
            y: str

        class OutputModel(BaseModel):
            result: float

        class TestNode(BaseWorkNode):
            @classmethod
            def input_model(cls):
                return InputModel

            @classmethod
            def output_model(cls):
                return OutputModel

            def run(self, input: InputModel) -> OutputModel:
                return OutputModel(result=input.x * 1.5 + len(input.y))

        assert TestNode.input_model() is InputModel
        assert TestNode.output_model() is OutputModel
        node = TestNode()
        output = node.run(InputModel(x=10, y="abc"))
        assert output.result == 18.0
