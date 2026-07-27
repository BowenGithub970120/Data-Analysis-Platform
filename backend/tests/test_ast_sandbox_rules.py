"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.generate.ast_sandbox — 编辑规则增强
覆盖：
  - 禁止名称检查 + 建议提示（_SUGGESTION_MAP）
  - 白名单导入（允许 pandas/numpy/math/statistics）
  - 非白名单导入拒绝
  - _find_similar() 编辑距离
  - _ClassCodeVisitor 白名单导入模式
"""

from __future__ import annotations

import pytest

from backend.src.apps.strategies.infrastructure.factor_engine.generate.ast_sandbox import (
    _ALLOWED_PYTHON_IMPORTS,
    _SUGGESTION_MAP,
    ASTSandboxError,
    _find_similar,
    check_class_code,
    check_formula,
)

# ── _SUGGESTION_MAP 测试 ──────────────────────────────────────────────────


class TestSuggestionMap:
    """测试禁止名称建议映射"""

    def test_os_has_suggestion(self):
        assert "os" in _SUGGESTION_MAP

    def test_eval_has_suggestion(self):
        assert "eval" in _SUGGESTION_MAP

    def test_exec_has_suggestion(self):
        assert "exec" in _SUGGESTION_MAP

    def test_open_has_suggestion(self):
        assert "open" in _SUGGESTION_MAP

    def test_getattr_has_suggestion(self):
        assert "getattr" in _SUGGESTION_MAP

    def test_setattr_has_suggestion(self):
        assert "setattr" in _SUGGESTION_MAP

    def test_import_has_suggestion(self):
        assert "__import__" in _SUGGESTION_MAP

    def test_subprocess_has_suggestion(self):
        assert "subprocess" in _SUGGESTION_MAP

    def test_sys_has_suggestion(self):
        assert "sys" in _SUGGESTION_MAP


class TestForbiddenNamesWithSuggestion:
    """测试禁止名称 + 建议提示的输出"""

    def test_os_name_error_contains_suggestion(self):
        with pytest.raises(ASTSandboxError, match="建议"):
            check_formula("os", allowed_names=set())

    def test_eval_call_error_contains_suggestion(self):
        with pytest.raises(ASTSandboxError, match="建议"):
            check_formula("eval('1+1')", allowed_names=set())

    def test_exec_call_error_contains_suggestion(self):
        with pytest.raises(ASTSandboxError, match="建议"):
            check_formula("exec('1')", allowed_names=set())

    def test_open_call_error_contains_suggestion(self):
        with pytest.raises(ASTSandboxError, match="禁止文件操作"):
            check_formula("open('x')", allowed_names=set())

    def test_getattr_call_error_contains_suggestion(self):
        with pytest.raises(ASTSandboxError, match="直接访问属性"):
            check_formula("getattr(x, 'y')", allowed_names=set())

    def test_import_name_error_contains_suggestion(self):
        with pytest.raises(ASTSandboxError, match="允许的导入"):
            check_formula("__import__('os')", allowed_names=set())


# ── _find_similar 测试 ────────────────────────────────────────────────────


class TestFindSimilar:
    """测试编辑距离模糊匹配"""

    def test_exact_match_returns_none(self):
        """完全匹配不算"相似"，返回 None"""
        result = _find_similar("CLOSE", {"CLOSE"})
        assert result is None

    def test_one_char_off(self):
        """1 个字符差异应匹配到"""
        result = _find_similar("CLOCE", {"CLOSE"})
        assert result == "CLOSE"

    def test_two_chars_off(self):
        """2 个字符差异应匹配到"""
        result = _find_similar("CLSEE", {"CLOSE"})
        assert result == "CLOSE"

    def test_empty_candidates(self):
        result = _find_similar("CLOSE", set())
        assert result is None

    def test_case_insensitive_fuzzy_match(self):
        """大小写不同的模糊匹配（非精确匹配）应工作"""
        # "cloze" vs "CLOSE": d=1 (case insensitive), 应返回 CLOSE
        result = _find_similar("cloze", {"CLOSE"})
        assert result == "CLOSE"

    def test_case_insensitive_exact_match_returns_none(self):
        """大小写不同的精确匹配返回 None（d=0 表示"相同"，不算相似）"""
        result = _find_similar("close", {"CLOSE"})
        # "close" vs "CLOSE": case-insensitive distance=0, returns None
        assert result is None

    def test_no_match_too_far(self):
        result = _find_similar("XYZABC", {"CLOSE", "OPEN"})
        assert result is None

    def test_picks_closest_match(self):
        """多个候选时选择编辑距离最小的"""
        result = _find_similar("CLSE", {"CLOSE", "CAUSE"})
        assert result == "CLOSE"

    def test_ma_typo(self):
        """模拟 MA 算子名打错"""
        result = _find_similar("M", {"MA", "EMA", "SMA"})
        # M vs MA: d=1, M vs EMA: d=2, M vs SMA: d=2
        assert result == "MA"

    def test_returns_none_for_distance_gt_2(self):
        """编辑距离>2 不匹配"""
        result = _find_similar("ABCDEF", {"CLOSE"})
        assert result is None


# ── 白名单导入测试 ──────────────────────────────────────────────────────


class TestAllowedPythonImports:
    """测试 Python 模式白名单导入"""

    def test_allowed_imports_contains_pandas(self):
        assert "pandas" in _ALLOWED_PYTHON_IMPORTS

    def test_allowed_imports_contains_numpy(self):
        assert "numpy" in _ALLOWED_PYTHON_IMPORTS

    def test_allowed_imports_contains_math(self):
        assert "math" in _ALLOWED_PYTHON_IMPORTS

    def test_allowed_imports_contains_statistics(self):
        assert "statistics" in _ALLOWED_PYTHON_IMPORTS


class TestClassCodeAllowedImports:
    """测试 _ClassCodeVisitor 允许白名单导入"""

    def test_import_pandas_passes(self):
        code = """
import pandas as pd

class MyFactor:
    def compute(self, df):
        return df['close']
"""
        check_class_code(code)

    def test_import_numpy_passes(self):
        code = """
import numpy as np

class MyFactor:
    def compute(self, df):
        return df['close']
"""
        check_class_code(code)

    def test_import_math_passes(self):
        code = """
import math

class MyFactor:
    def compute(self, df):
        return df['close']
"""
        check_class_code(code)

    def test_import_statistics_passes(self):
        code = """
import statistics

class MyFactor:
    def compute(self, df):
        return df['close']
"""
        check_class_code(code)

    def test_from_pandas_import_passes(self):
        code = """
from pandas import DataFrame

class MyFactor:
    def compute(self, df):
        return df['close']
"""
        check_class_code(code)

    def test_from_numpy_import_passes(self):
        code = """
from numpy import array

class MyFactor:
    def compute(self, df):
        return df['close']
"""
        check_class_code(code)

    def test_from_math_import_passes(self):
        code = """
from math import sqrt

class MyFactor:
    def compute(self, df):
        return df['close']
"""
        check_class_code(code)

    def test_from_statistics_import_passes(self):
        code = """
from statistics import mean

class MyFactor:
    def compute(self, df):
        return df['close']
"""
        check_class_code(code)


class TestClassCodeForbiddenImports:
    """测试 _ClassCodeVisitor 拒绝非白名单导入"""

    def test_import_os_blocked(self):
        code = """
import os

class MyFactor:
    def compute(self, df):
        return df['close']
"""
        with pytest.raises(ASTSandboxError, match="禁止导入"):
            check_class_code(code)

    def test_import_sys_blocked(self):
        code = """
import sys

class MyFactor:
    def compute(self, df):
        return df['close']
"""
        with pytest.raises(ASTSandboxError, match="禁止导入"):
            check_class_code(code)

    def test_import_subprocess_blocked(self):
        code = """
import subprocess

class MyFactor:
    def compute(self, df):
        return df['close']
"""
        with pytest.raises(ASTSandboxError, match="禁止导入"):
            check_class_code(code)

    def test_from_os_import_blocked(self):
        code = """
from os import system

class MyFactor:
    def compute(self, df):
        return df['close']
"""
        with pytest.raises(ASTSandboxError, match="禁止从"):
            check_class_code(code)

    def test_import_pickle_blocked(self):
        code = """
import pickle

class MyFactor:
    def compute(self, df):
        return df['close']
"""
        with pytest.raises(ASTSandboxError, match="禁止导入"):
            check_class_code(code)

    def test_import_socket_blocked(self):
        code = """
import socket

class MyFactor:
    def compute(self, df):
        return df['close']
"""
        with pytest.raises(ASTSandboxError, match="禁止导入"):
            check_class_code(code)

    def test_error_message_shows_allowed_imports(self):
        """错误消息应包含允许的导入列表"""
        code = "import os"
        with pytest.raises(ASTSandboxError, match="pandas"):
            check_class_code(code)


# ── 公式模式 Name 访问带建议 ──────────────────────────────────────────────


class TestFormulaNameWithSuggestion:
    """测试公式模式中未知名称带模糊建议"""

    def test_unknown_name_warns_similar(self, caplog):
        """未知名称应产生 warning 日志含模糊建议"""
        import logging

        with caplog.at_level(
            logging.WARNING, logger="backend.src.apps.strategies.infrastructure.factor_engine.generate.ast_sandbox"
        ):
            check_formula("CLOZE", allowed_names={"CLOSE"})
        assert "CLOZE" in caplog.text or "CLOSE" in caplog.text

    def test_forbidden_name_in_formula_gets_suggestion(self):
        """公式模式中禁止名称应带建议"""
        with pytest.raises(ASTSandboxError, match="建议：无需文件系统操作"):
            check_formula("os", allowed_names=set())


# ── BUG: FactorBase import blocked by _ClassCodeVisitor ──────────────────


class TestFactorBaseImportAllowed:
    """验证 FactorBase 导入现在被允许（BUG 已修复）"""

    def test_import_factorbase_should_pass(self):
        """FactorBase 导入应被允许"""
        code = """
from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase

class MyFactor(FactorBase):
    def compute(self, df):
        return df['close']
"""
        check_class_code(code)
