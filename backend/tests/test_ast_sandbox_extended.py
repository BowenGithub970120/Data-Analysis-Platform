"""
测试 ast_sandbox — ClassCodeVisitor 和 check_formula exec 模式
"""

from __future__ import annotations

import pytest

from backend.src.apps.strategies.infrastructure.factor_engine.generate.ast_sandbox import (
    ASTSandboxError,
    check_class_code,
    check_formula,
    safe_compile,
)


class TestCheckFormulaExecMode:
    def test_multi_line_exec_mode_passes(self):
        code = "x = CLOSE + 1\ny = x * 2"
        check_formula(code, allowed_names={"CLOSE"})

    def test_exec_mode_with_stmt_passes(self):
        code = "if CLOSE > 10:\n    result = 1\nelse:\n    result = 0"
        check_formula(code, allowed_names={"CLOSE"})

    def test_exec_mode_blocks_import(self):
        code = "x = CLOSE\nimport os"
        with pytest.raises(ASTSandboxError, match="import"):
            check_formula(code, allowed_names={"CLOSE"})


class TestClassCodeVisitorEdgeCases:
    def test_blocks_yield_in_class(self):
        code = """
class MyFactor:
    def compute(self, df):
        yield 1
"""
        with pytest.raises(ASTSandboxError, match="yield"):
            check_class_code(code)

    def test_blocks_yield_from_in_class(self):
        code = """
class MyFactor:
    def compute(self, df):
        yield from [1, 2, 3]
"""
        with pytest.raises(ASTSandboxError, match="yield from"):
            check_class_code(code)

    def test_blocks_await_in_class(self):
        code = """
class MyFactor:
    async def compute(self, df):
        await some_coro()
"""
        with pytest.raises(ASTSandboxError, match="await"):
            check_class_code(code)

    def test_blocks_from_import_in_class(self):
        code = """
class MyFactor:
    def compute(self, df):
        from os import system
        return df['close']
"""
        with pytest.raises(ASTSandboxError, match="import"):
            check_class_code(code)

    def test_blocks_eval_call_in_class(self):
        code = """
class MyFactor:
    def compute(self, df):
        eval('1+1')
"""
        with pytest.raises(ASTSandboxError, match="eval"):
            check_class_code(code)

    def test_blocks_exec_call_in_class(self):
        code = """
class MyFactor:
    def compute(self, df):
        exec('print(1)')
"""
        with pytest.raises(ASTSandboxError, match="exec"):
            check_class_code(code)

    def test_blocks_subprocess_in_class(self):
        code = """
class MyFactor:
    def compute(self, df):
        subprocess.call('ls')
"""
        with pytest.raises(ASTSandboxError):
            check_class_code(code)

    def test_blocks_globals_name_in_class(self):
        code = """
class MyFactor:
    def compute(self, df):
        return globals
"""
        with pytest.raises(ASTSandboxError):
            check_class_code(code)

    def test_blocks_dunder_attr_in_class(self):
        code = """
class MyFactor:
    def compute(self, df):
        return df.__class__
"""
        with pytest.raises(ASTSandboxError, match="dunder"):
            check_class_code(code)

    def test_valid_class_with_lambda_passes(self):
        code = """
class MyFactor:
    def compute(self, df):
        return sorted(df, key=lambda x: x['close'])
"""
        check_class_code(code)

    def test_valid_class_with_math_passes(self):
        code = """
class MyFactor:
    def compute(self, df):
        return abs(-5) + round(3.14)
"""
        check_class_code(code)


class TestSafeCompileExecMode:
    def test_exec_mode_fallback(self):
        code = safe_compile("x = 1 + 2", allowed_names=set())
        assert code is not None

    def test_exec_mode_with_if(self):
        code = safe_compile("if True:\n    x = 1", allowed_names=set())
        assert code is not None
