"""
单元测试: backend/src/apps/backtest/infrastructure/backtrader_engine/user_strategy_loader.py

覆盖要点：
- _StrategySafetyVisitor（AST 安全检查）
- UserStrategyValidationError
- _normalize_user_strategy_class
- compile_user_strategy
- _build_user_strategy_module
- 允许/禁止导入、函数调用等
"""

import ast

import pytest

# ── UserStrategyValidationError 测试 ────────────────────────────────────────


class TestUserStrategyValidationError:
    def test_is_value_error(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
        )

        exc = UserStrategyValidationError("test error")
        assert isinstance(exc, ValueError)
        assert isinstance(exc, Exception)
        assert str(exc) == "test error"


# ── _StrategySafetyVisitor 测试 ─────────────────────────────────────────────


class TestStrategySafetyVisitor:
    def _check_code(self, code: str):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            _StrategySafetyVisitor,
        )

        tree = ast.parse(code)
        visitor = _StrategySafetyVisitor()
        try:
            visitor.visit(tree)
            return True, None
        except UserStrategyValidationError as e:
            return False, str(e)

    def test_allowed_imports(self):
        ok, err = self._check_code("import math\nimport numpy as np")
        assert ok is True

    def test_forbidden_import_os(self):
        ok, err = self._check_code("import os")
        assert ok is False
        assert "os" in err

    def test_forbidden_import_sys(self):
        ok, err = self._check_code("import sys")
        assert ok is False
        assert "sys" in err

    def test_forbidden_import_subprocess(self):
        ok, err = self._check_code("import subprocess")
        assert ok is False
        assert "subprocess" in err

    def test_allowed_from_import(self):
        ok, err = self._check_code("from math import sqrt\nfrom numpy import array")
        assert ok is True

    def test_forbidden_from_import(self):
        ok, err = self._check_code("from os import path")
        assert ok is False

    def test_allowed_future_import(self):
        ok, err = self._check_code("from __future__ import annotations")
        assert ok is True

    def test_allowed_backtrader_import(self):
        ok, err = self._check_code("import backtrader as bt")
        assert ok is True

    def test_allowed_backend_import(self):
        ok, err = self._check_code(
            "from backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.base import BaseStrategy"
        )
        assert ok is False  # import now blocked by updated security checker

    def test_allowed_pandas_import(self):
        ok, err = self._check_code("import pandas as pd")
        assert ok is True

    def test_forbidden_call_exec(self):
        ok, err = self._check_code("x = exec('print(1)')")
        assert ok is False
        assert "exec" in err

    def test_forbidden_call_eval(self):
        ok, err = self._check_code("x = eval('1+1')")
        assert ok is False
        assert "eval" in err

    def test_forbidden_call_open(self):
        ok, err = self._check_code("f = open('file.txt')")
        assert ok is False
        assert "open" in err

    def test_forbidden_call_compile(self):
        ok, err = self._check_code("c = compile('x=1', 'file', 'exec')")
        assert ok is False
        assert "compile" in err

    def test_forbidden_call___import__(self):
        ok, err = self._check_code("m = __import__('os')")
        assert ok is False
        assert "__import__" in err

    def test_forbidden_call_input(self):
        ok, err = self._check_code("x = input('enter')")
        assert ok is False
        assert "input" in err

    def test_forbidden_call_globals(self):
        ok, err = self._check_code("g = globals()")
        assert ok is False
        assert "globals" in err

    def test_forbidden_call_popen(self):
        ok, err = self._check_code("p = popen('ls')")
        assert ok is False
        assert "popen" in err

    def test_forbidden_os_attribute(self):
        ok, err = self._check_code("os.path.join('a', 'b')")
        # Even though os is not imported, attribute access to os should be blocked
        assert ok is False
        assert "os" in err

    def test_forbidden_with_statement(self):
        ok, err = self._check_code("with open('f') as f:\n    pass")
        assert ok is False
        assert "with" in err.lower()

    def test_allowed_try_statement(self):
        ok, err = self._check_code("try:\n    x = 1\nexcept:\n    pass")
        assert ok is True

    def test_safe_math_call(self):
        ok, err = self._check_code("x = math.sqrt(4)")
        assert ok is True

    def test_forbidden_read_csv(self):
        # read_csv is in FORBIDDEN_CALL_NAMES but only catches bare calls like read_csv()
        # pd.read_csv() uses attribute access which isn't blocked unless pd is in forbidden bases
        ok, err = self._check_code("read_csv('file.csv')")
        assert ok is False
        assert "read_csv" in err

    def test_resolve_root_name(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            _StrategySafetyVisitor,
        )

        visitor = _StrategySafetyVisitor()
        # Simple name
        node = ast.parse("x").body[0].value
        assert visitor._resolve_root_name(node) == "x"
        # Attribute chain
        node = ast.parse("os.path.join").body[0].value
        assert visitor._resolve_root_name(node) == "os"
        # Complex expression
        node = ast.parse("func().attr").body[0].value
        assert visitor._resolve_root_name(node) is None


# ── compile_user_strategy 测试 ─────────────────────────────────────────────


class TestCompileUserStrategy:
    def _valid_strategy_code(self):
        return """
import backtrader as bt

class MyStrategy(bt.Strategy):
    params = (("period", 20),)

    def __init__(self):
        self.sma = bt.indicators.SMA(self.data.close, period=self.params.period)

    def next(self):
        if self.data.close[0] > self.sma[0]:
            self.buy()
"""

    def test_valid_strategy(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            compile_user_strategy,
        )

        cls, name = compile_user_strategy(self._valid_strategy_code())
        assert name == "MyStrategy"
        assert cls is not None

    def test_empty_code(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            compile_user_strategy,
        )

        with pytest.raises(UserStrategyValidationError, match="策略代码为空"):
            compile_user_strategy("")

    def test_syntax_error(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            compile_user_strategy,
        )

        with pytest.raises(UserStrategyValidationError, match="语法错误"):
            compile_user_strategy("def broken(:\n    pass")

    def test_missing_strategy_class(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            compile_user_strategy,
        )

        with pytest.raises(UserStrategyValidationError, match="未找到策略类"):
            compile_user_strategy("x = 1")

    def test_forbidden_import(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            compile_user_strategy,
        )

        code = """
import os
class BadStrategy(bt.Strategy):
    pass
"""
        with pytest.raises(UserStrategyValidationError, match="不允许导入"):
            compile_user_strategy(code)

    def test_strategy_inheriting_base_strategy(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            compile_user_strategy,
        )

        code = """
from backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.base import BaseStrategy

class MyStrategy(BaseStrategy):
    def next(self):
        pass
"""
        with pytest.raises(UserStrategyValidationError, match="不允许导入"):
            compile_user_strategy(code)

    def test_strategy_inheriting_strategy(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            compile_user_strategy,
        )

        code = """
class MyStrategy(bt.Strategy):
    def next(self):
        pass
"""
        cls, name = compile_user_strategy(code)
        assert name == "MyStrategy"

    def test_forbidden_with_statement(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            compile_user_strategy,
        )

        code = """
class MyStrategy(bt.Strategy):
    def next(self):
        with some_ctx() as ctx:
            pass
"""
        with pytest.raises(UserStrategyValidationError, match="with"):
            compile_user_strategy(code)


# ── _normalize_user_strategy_class 测试 ────────────────────────────────────


class TestNormalizeUserStrategyClass:
    def test_base_strategy_subclass_passthrough(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.base import BaseStrategy
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            _normalize_user_strategy_class,
        )

        class MyStrat(BaseStrategy):
            pass

        result = _normalize_user_strategy_class(MyStrat)
        assert result is MyStrat

    def test_raw_bt_strategy_gets_methods(self):
        import backtrader as bt

        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            _normalize_user_strategy_class,
        )

        class MyStrat(bt.Strategy):
            params = (("period", 20),)

        normalized = _normalize_user_strategy_class(MyStrat)
        # Should have BaseStrategy methods injected
        assert hasattr(normalized, "get_kline_data")
        assert hasattr(normalized, "get_trades")
        assert hasattr(normalized, "get_equity_curve")
        assert hasattr(normalized, "get_drawdown_curve")
        assert hasattr(normalized, "log")
        assert hasattr(normalized, "_record_kline")
        assert hasattr(normalized, "_record_equity")

    def test_normalized_strategy_has_bootstrap(self):
        import backtrader as bt

        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            _normalize_user_strategy_class,
        )

        class MyStrat(bt.Strategy):
            pass

        normalized = _normalize_user_strategy_class(MyStrat)
        # _bootstrap_runtime_state is called in __init__, not a class attribute
        # But _record_kline and other methods are injected
        assert hasattr(normalized, "_record_kline")
        assert hasattr(normalized, "_record_equity")
        assert hasattr(normalized, "_create_trade_row")
        assert hasattr(normalized, "_open_position_trade")
        assert hasattr(normalized, "_close_position_trade")


# ── _build_user_strategy_module 测试 ───────────────────────────────────────


class TestBuildUserStrategyModule:
    def test_module_structure(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            _build_user_strategy_module,
        )

        module = _build_user_strategy_module("test_module_xyz")
        assert module.__name__ == "test_module_xyz"
        assert module.__file__ == "user_strategy.py"
        assert "bt" in module.__dict__
        assert "BaseStrategy" in module.__dict__

    def test_module_registered_in_sys(self):
        import sys

        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            _build_user_strategy_module,
        )

        mod_name = "test_module_unique_12345"
        module = _build_user_strategy_module(mod_name)
        assert sys.modules.get(mod_name) is module
        # Cleanup
        sys.modules.pop(mod_name, None)
