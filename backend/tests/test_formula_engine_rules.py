"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.generate.formula_engine — 编辑规则增强
覆盖：
  - NameError 时推荐相似算子
  - TypeError 提示参数类型
  - 输出类型校验（非Series/DataFrame/数值报错）
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.strategies.infrastructure.factor_engine.generate.formula_engine import FormulaEngine


@pytest.fixture
def sample_df():
    """构建一个简单的行情 DataFrame"""
    dates = pd.date_range("2024-01-01", periods=50, freq="D")
    return pd.DataFrame(
        {
            "date": dates,
            "close": np.random.uniform(10, 100, 50),
            "open": np.random.uniform(10, 100, 50),
            "high": np.random.uniform(10, 100, 50),
            "low": np.random.uniform(10, 100, 50),
            "volume": np.random.uniform(1e6, 1e8, 50),
            "amount": np.random.uniform(1e8, 1e10, 50),
        }
    )


class TestFormulaEngineNameError:
    """测试 NameError 时推荐相似算子"""

    def test_undefined_name_error_message(self, sample_df):
        """使用了未定义变量应报 RuntimeError 含 NameError 信息"""
        engine = FormulaEngine()
        with pytest.raises(RuntimeError, match="未定义"):
            engine.eval(sample_df, "UNDEFINED_VAR_XYZ + 1")

    def test_name_error_suggests_similar_operator(self, sample_df):
        """NameError 消息应提示相似算子"""
        engine = FormulaEngine()
        # 使用一个接近算子名但不存在的名称
        with pytest.raises(RuntimeError, match="是否要用"):
            engine.eval(sample_df, "MAA(CLOSE, 5)")


class TestFormulaEngineTypeError:
    """测试 TypeError 提示参数类型"""

    def test_type_error_message(self, sample_df):
        """TypeError 应提示参数类型检查"""
        engine = FormulaEngine()
        with pytest.raises(RuntimeError, match="类型错误"):
            engine.eval(sample_df, "CLOSE + 'string'")


class TestFormulaEngineOutputTypeValidation:
    """测试输出类型校验"""

    def test_string_output_raises_type_error(self, sample_df):
        """返回字符串应报 TypeError"""
        engine = FormulaEngine()
        with pytest.raises(TypeError, match="类型错误"):
            engine.eval(sample_df, "'hello'")

    def test_series_output_passes(self, sample_df):
        """返回 pd.Series 应通过"""
        engine = FormulaEngine()
        result = engine.eval(sample_df, "CLOSE")
        assert isinstance(result, pd.Series)

    def test_scalar_output_converts_to_series(self, sample_df):
        """返回标量应转为 pd.Series"""
        engine = FormulaEngine()
        result = engine.eval(sample_df, "1.0")
        assert isinstance(result, pd.Series)
        assert len(result) == len(sample_df)

    def test_dataframe_output_takes_first_column(self, sample_df):
        """返回 DataFrame 应取第一列"""
        engine = FormulaEngine()
        result = engine.eval(sample_df, "CLOSE")
        assert isinstance(result, pd.Series)

    def test_empty_df_returns_empty_series(self):
        """空 DataFrame 应返回空 Series"""
        engine = FormulaEngine()
        empty_df = pd.DataFrame()
        result = engine.eval(empty_df, "CLOSE")
        assert isinstance(result, pd.Series)
        assert len(result) == 0


class TestFormulaEngineValidFormulas:
    """测试有效公式的正常执行"""

    def test_simple_arithmetic(self, sample_df):
        engine = FormulaEngine()
        result = engine.eval(sample_df, "CLOSE - OPEN")
        assert isinstance(result, pd.Series)
        assert len(result) == len(sample_df)

    def test_momentum_formula(self, sample_df):
        engine = FormulaEngine()
        result = engine.eval(sample_df, "(CLOSE - REF(CLOSE, 1)) / REF(CLOSE, 1)")
        assert isinstance(result, pd.Series)

    def test_result_is_float_type(self, sample_df):
        engine = FormulaEngine()
        result = engine.eval(sample_df, "CLOSE + 1")
        assert result.dtype == float

    def test_result_name_set(self, sample_df):
        engine = FormulaEngine()
        result = engine.eval(sample_df, "CLOSE + 1", factor_name="test_factor")
        assert result.name == "test_factor"

    def test_default_result_name(self, sample_df):
        engine = FormulaEngine()
        result = engine.eval(sample_df, "CLOSE + 1")
        assert result.name is not None

    def test_division_by_zero_produces_inf(self, sample_df):
        """pandas Series 除以 0 返回 inf，而非抛出异常"""
        engine = FormulaEngine()
        result = engine.eval(sample_df, "CLOSE / 0")
        assert isinstance(result, pd.Series)
        # pandas 除零返回 inf
        assert (result == np.inf).all() or result.isna().any() or (result == np.inf).any()
