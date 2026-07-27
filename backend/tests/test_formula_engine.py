"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.generate.formula_engine — 因子公式引擎
"""

from __future__ import annotations

import pandas as pd
import pytest

from backend.src.apps.strategies.infrastructure.factor_engine.generate.ast_sandbox import ASTSandboxError
from backend.src.apps.strategies.infrastructure.factor_engine.generate.formula_engine import FormulaEngine


@pytest.fixture
def engine():
    return FormulaEngine()


@pytest.fixture
def market_df():
    n = 10  # noqa: F841
    return pd.DataFrame(
        {
            "date": ["2024-01-01"] * 5 + ["2024-01-02"] * 5,
            "symbol": ["A", "B", "C", "D", "E", "A", "B", "C", "D", "E"],
            "close": ([10.0, 20.0, 30.0, 40.0, 50.0] + [10.5, 21.0, 31.5, 42.0, 52.5]),
            "open": [9.5, 19.5, 29.5, 39.5, 49.5, 10.0, 20.0, 30.0, 40.0, 50.0],
            "high": [10.5, 20.5, 30.5, 40.5, 50.5, 11.0, 22.0, 32.0, 43.0, 53.0],
            "low": [9.0, 19.0, 29.0, 39.0, 49.0, 9.5, 19.5, 29.5, 39.5, 49.5],
            "volume": [100, 200, 300, 400, 500, 110, 210, 310, 410, 510],
        }
    )


class TestFormulaEngineInit:
    def test_operator_names_populated(self, engine):
        assert len(engine._operator_names) > 30
        assert "SUM" in engine._operator_names
        assert "MA" in engine._operator_names
        assert "RANK" in engine._operator_names

    def test_code_cache_starts_empty(self, engine):
        assert len(engine._code_cache) == 0


class TestBuildNamespace:
    def test_contains_builtins(self, engine, market_df):
        ns = engine._build_namespace(market_df)
        assert "pd" in ns
        assert "np" in ns
        assert "math" in ns
        assert "nan" in ns

    def test_contains_df_columns_lowercase(self, engine, market_df):
        ns = engine._build_namespace(market_df)
        assert "close" in ns
        assert "open" in ns

    def test_contains_df_columns_uppercase(self, engine, market_df):
        ns = engine._build_namespace(market_df)
        assert "CLOSE" in ns
        assert "OPEN" in ns
        assert "HIGH" in ns

    def test_contains_operators(self, engine, market_df):
        ns = engine._build_namespace(market_df)
        assert "SUM" in ns
        assert callable(ns["SUM"])

    def test_cap_alias(self, engine, market_df):
        df = market_df.copy()
        df["total_mv"] = [1000000] * 10
        ns = engine._build_namespace(df)
        assert "TOTAL_MV" in ns
        assert "CAP" in ns


class TestGetCode:
    def test_caching(self, engine):
        code1 = engine._get_code("CLOSE + 1")
        code2 = engine._get_code("CLOSE + 1")
        assert code1 is code2
        assert len(engine._code_cache) == 1

    def test_different_formulas(self, engine):
        engine._get_code("CLOSE + 1")
        engine._get_code("OPEN + 2")
        assert len(engine._code_cache) == 2

    def test_invalid_formula_raises(self, engine):
        with pytest.raises(Exception):
            engine._get_code("__import__('os')")


class TestEval:
    def test_empty_df(self, engine):
        result = engine.eval(pd.DataFrame(), "CLOSE + 1")
        assert result.empty

    def test_simple_arithmetic(self, engine, market_df):
        result = engine.eval(market_df, "1 + 2")
        assert (result == 3.0).all()

    def test_column_reference(self, engine, market_df):
        result = engine.eval(market_df, "close")
        assert len(result) == 10

    def test_uppercase_column(self, engine, market_df):
        result = engine.eval(market_df, "CLOSE")
        assert len(result) == 10

    def test_operator_call(self, engine, market_df):
        result = engine.eval(market_df, "REF(CLOSE, 1)")
        assert pd.isna(result.iloc[0])

    def test_complex_formula(self, engine, market_df):
        result = engine.eval(market_df, "(CLOSE - REF(CLOSE, 1)) / REF(CLOSE, 1)")
        assert len(result) == 10

    def test_factor_name_assigned(self, engine, market_df):
        result = engine.eval(market_df, "CLOSE", factor_name="price")
        assert result.name == "price"

    def test_scalar_result_wrapped(self, engine, market_df):
        result = engine.eval(market_df, "5")
        assert len(result) == 10
        assert isinstance(result, pd.Series)

    def test_insecure_code_blocked(self, engine, market_df):
        with pytest.raises(ASTSandboxError):
            engine.eval(market_df, "exec('bad')")

    def test_formula_cache_used(self, engine, market_df):
        engine.eval(market_df, "CLOSE + 1")
        assert len(engine._code_cache) == 1
        engine.eval(market_df, "CLOSE + 1")
        assert len(engine._code_cache) == 1


class TestEvalBatch:
    def test_empty_df(self, engine):
        result = engine.eval_batch(pd.DataFrame(), ["CLOSE + 1"])
        assert result.empty

    def test_basic_batch(self, engine, market_df):
        result = engine.eval_batch(market_df, ["1+1", "2+2"], names=["a", "b"])
        assert "a" in result.columns
        assert "b" in result.columns
        assert (result["a"] == 2.0).all()

    def test_auto_names(self, engine, market_df):
        result = engine.eval_batch(market_df, ["1+1"])
        assert "factor_1" in result.columns

    def test_preserves_meta_columns(self, engine, market_df):
        result = engine.eval_batch(market_df, ["1+1"])
        assert "date" in result.columns

    def test_failed_factor_fills_nan(self, engine, market_df):
        result = engine.eval_batch(market_df, ["1/0"], names=["bad"])
        assert "bad" in result.columns

    def test_multiple_formulas(self, engine, market_df):
        result = engine.eval_batch(
            market_df,
            ["CLOSE", "CLOSE - REF(CLOSE, 1)"],
            names=["price", "diff"],
        )
        assert "price" in result.columns
        assert "diff" in result.columns
