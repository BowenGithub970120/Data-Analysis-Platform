"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.generate.ast_sandbox — AST 安全沙箱
"""

from __future__ import annotations

import pytest

from backend.src.apps.strategies.infrastructure.factor_engine.generate.ast_sandbox import (
    ASTSandboxError,
    check_class_code,
    check_formula,
    safe_compile,
)


class TestASTSandboxError:
    def test_base_exception(self):
        assert issubclass(ASTSandboxError, ValueError)

    def test_can_be_raised(self):
        with pytest.raises(ASTSandboxError):
            raise ASTSandboxError("测试错误")


class TestCheckFormula:
    def test_simple_arithmetic_passes(self):
        check_formula("CLOSE + OPEN", allowed_names={"CLOSE", "OPEN"})

    def test_allowed_function_call(self):
        check_formula("SUM(CLOSE, 5)", allowed_names={"SUM", "CLOSE"})

    def test_nested_function_call(self):
        check_formula(
            "MA(CLOSE, 5) - REF(CLOSE, 1)",
            allowed_names={"MA", "REF", "CLOSE"},
        )

    def test_blocks_import(self):
        with pytest.raises(ASTSandboxError, match="import"):
            check_formula("import os", allowed_names=set())

    def test_blocks_from_import(self):
        with pytest.raises(ASTSandboxError, match="import"):
            check_formula("from os import system", allowed_names=set())

    def test_blocks_dunder_attribute(self):
        with pytest.raises(ASTSandboxError, match="dunder"):
            check_formula("().__class__.__bases__", allowed_names=set())

    def test_blocks_function_def(self):
        with pytest.raises(ASTSandboxError, match="函数"):
            check_formula("def f(): return 1", allowed_names=set())

    def test_blocks_class_def(self):
        with pytest.raises(ASTSandboxError, match="类"):
            check_formula("class X: pass", allowed_names=set())

    def test_blocks_lambda(self):
        with pytest.raises(ASTSandboxError, match="lambda"):
            check_formula("lambda x: x+1", allowed_names=set())

    def test_blocks_yield(self):
        with pytest.raises(ASTSandboxError, match="yield"):
            check_formula("(yield 1)", allowed_names=set())

    def test_blocks_await(self):
        with pytest.raises(ASTSandboxError, match="await"):
            check_formula("await x", allowed_names=set())

    def test_blocks_forbidden_name(self):
        with pytest.raises(ASTSandboxError, match="eval"):
            check_formula("eval('1+1')", allowed_names=set())

    def test_blocks_forbidden_call(self):
        with pytest.raises(ASTSandboxError, match="exec"):
            check_formula("exec('print(1)')", allowed_names=set())

    def test_blocks_open(self):
        with pytest.raises(ASTSandboxError, match="open"):
            check_formula("open('/etc/passwd')", allowed_names=set())

    def test_blocks_getattr(self):
        with pytest.raises(ASTSandboxError, match="getattr"):
            check_formula("getattr(x, 'y')", allowed_names=set())

    def test_blocks_globals(self):
        with pytest.raises(ASTSandboxError, match="globals"):
            check_formula("globals()", allowed_names=set())

    def test_blocks_breakpoint(self):
        with pytest.raises(ASTSandboxError, match="breakpoint"):
            check_formula("breakpoint()", allowed_names=set())

    def test_blocks_os_module(self):
        with pytest.raises(ASTSandboxError):
            check_formula("os", allowed_names=set())

    def test_syntax_error(self):
        with pytest.raises(SyntaxError):
            check_formula("(1 + 2", allowed_names=set())

    def test_constant_folding(self):
        check_formula("1 + 2 * 3", allowed_names=set())

    def test_white_list_names(self):
        check_formula("True + False", allowed_names=set())
        check_formula("abs(-5)", allowed_names=set())

    def test_str_literal(self):
        check_formula("'hello' + ' world'", allowed_names=set())

    def test_list_literal(self):
        check_formula("[1, 2, 3]", allowed_names=set())

    def test_bool_ops(self):
        check_formula("CLOSE > 10 and VOLUME < 1000", allowed_names={"CLOSE", "VOLUME"})

    def test_comparison(self):
        check_formula("CLOSE >= OPEN", allowed_names={"CLOSE", "OPEN"})


class TestCheckClassCode:
    def test_simple_class_passes(self):
        code = """
class MyFactor:
    def compute(self, df):
        return df['close']
"""
        check_class_code(code)

    def test_blocks_import(self):
        code = """
class MyFactor:
    def compute(self, df):
        import os
        return df['close']
"""
        with pytest.raises(ASTSandboxError, match="import"):
            check_class_code(code)

    def test_blocks_dunder(self):
        code = """
class MyFactor:
    def compute(self, df):
        return df['close'].__class__
"""
        with pytest.raises(ASTSandboxError, match="dunder"):
            check_class_code(code)

    def test_blocks_os_name(self):
        code = """
class MyFactor:
    def compute(self, df):
        return os
"""
        with pytest.raises(ASTSandboxError):
            check_class_code(code)

    def test_syntax_error(self):
        with pytest.raises(SyntaxError):
            check_class_code("class MyFactor: def compute(self, df: return df['close']")


class TestSafeCompile:
    def test_simple_arithmetic(self):
        code = safe_compile("CLOSE + OPEN", allowed_names={"CLOSE", "OPEN"})
        result = eval(code, {"__builtins__": {}}, {"CLOSE": 10.0, "OPEN": 5.0})
        assert result == 15.0

    def test_function_call(self):
        code = safe_compile("SUM(CLOSE, 5)", allowed_names={"SUM", "CLOSE"})
        assert code is not None

    def test_blocks_import(self):
        with pytest.raises(ASTSandboxError):
            safe_compile("__import__('os').system('ls')", allowed_names={"CLOSE"})

    def test_constant_folding(self):
        code = safe_compile("1 + 2 * 3", allowed_names=set())
        result = eval(code, {"__builtins__": {}}, {})
        assert result == 7

    def test_unary_expr(self):
        code = safe_compile("-CLOSE", allowed_names={"CLOSE"})
        result = eval(code, {"__builtins__": {}}, {"CLOSE": 3.0})
        assert result == -3.0

    def test_allowed_name_ok(self):
        code = safe_compile("MA(CLOSE, 10)", allowed_names={"MA", "CLOSE"})
        assert code is not None
