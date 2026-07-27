"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.generate.factor_generator — 因子生成器
"""

from __future__ import annotations

import pandas as pd
import pytest

from backend.src.apps.strategies.infrastructure.factor_engine.generate.factor_generator import (
    BUILTIN_FACTOR_REGISTRY,
    AmountRatioFactor,
    FactorBase,
    FactorGenerator,
    Momentum1dFactor,
    Momentum5dFactor,
    Volatility20dFactor,
)


@pytest.fixture
def market_df():
    n = 10  # noqa: F841
    df = pd.DataFrame(
        {
            "date": ["2024-01-01"] * 5 + ["2024-01-02"] * 5,
            "symbol": ["A", "B", "C", "D", "E", "A", "B", "C", "D", "E"],
            "close": ([10.0, 20.0, 30.0, 40.0, 50.0] + [10.5, 21.0, 31.5, 42.0, 52.5]),
            "volume": [100, 200, 300, 400, 500, 110, 210, 310, 410, 510],
        }
    )
    return df


class TestFactorBase:
    def test_default_attributes(self):
        class TestFactor(FactorBase):
            name = "my_factor"

            def compute(self, df):
                return df["close"]

        factor = TestFactor()
        assert factor.name == "my_factor"
        assert factor.description == ""
        assert factor.category == "custom"

    def test_run_returns_series(self, market_df):
        class TestFactor(FactorBase):
            name = "test"

            def compute(self, df):
                return df["close"]

        factor = TestFactor()
        result = factor.run(market_df)
        assert isinstance(result, pd.Series)
        assert result.name == "test"
        assert len(result) == len(market_df)

    def test_run_converts_to_float(self, market_df):
        class TestFactor(FactorBase):
            name = "test"

            def compute(self, df):
                return [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]

        factor = TestFactor()
        result = factor.run(market_df)
        assert result.dtype == float

    def test_run_error_returns_nan(self, market_df):
        class TestFactor(FactorBase):
            name = "test"

            def compute(self, df):
                raise ValueError("compute error")

        factor = TestFactor()
        result = factor.run(market_df)
        assert result.isna().all()
        assert result.name == "test"


class TestMomentum1dFactor:
    def test_compute(self, market_df):
        factor = Momentum1dFactor()
        result = factor.run(market_df)
        assert isinstance(result, pd.Series)
        assert result.name == "momentum_1d"


class TestMomentum5dFactor:
    def test_compute(self, market_df):
        factor = Momentum5dFactor()
        result = factor.run(market_df)
        assert isinstance(result, pd.Series)


class TestVolatility20dFactor:
    def test_compute(self, market_df):
        factor = Volatility20dFactor()
        result = factor.run(market_df)
        assert isinstance(result, pd.Series)


class TestAmountRatioFactor:
    def test_compute_with_volume(self, market_df):
        factor = AmountRatioFactor()
        result = factor.run(market_df)
        assert isinstance(result, pd.Series)

    def test_compute_no_volume_col(self):
        df = pd.DataFrame(
            {
                "date": ["2024-01-01", "2024-01-02"],
                "symbol": ["A", "A"],
                "close": [10.0, 10.5],
            }
        )
        factor = AmountRatioFactor()
        result = factor.run(df)
        assert result.isna().all() or result.name == "amount_ratio_5d"


class TestBuiltinFactorRegistry:
    def test_contains_all_four(self):
        assert len(BUILTIN_FACTOR_REGISTRY) == 4
        assert "momentum_1d" in BUILTIN_FACTOR_REGISTRY
        assert "momentum_5d" in BUILTIN_FACTOR_REGISTRY
        assert "volatility_20d" in BUILTIN_FACTOR_REGISTRY
        assert "amount_ratio_5d" in BUILTIN_FACTOR_REGISTRY

    def test_all_entries_are_factorbase(self):
        for name, cls in BUILTIN_FACTOR_REGISTRY.items():
            assert issubclass(cls, FactorBase)


class TestFactorGenerator:
    def test_empty_df_returns_empty(self):
        gen = FactorGenerator()
        result = gen.run(pd.DataFrame())
        assert result.empty

    def test_builtin_names(self, market_df):
        gen = FactorGenerator(builtin_names=["momentum_1d"])
        result = gen.run(market_df)
        assert "momentum_1d" in result.columns

    def test_unknown_builtin_name(self, market_df):
        gen = FactorGenerator(builtin_names=["nonexistent_factor"])
        result = gen.run(market_df)
        assert "nonexistent_factor" in result.columns

    def test_custom_factor_instance(self, market_df):
        factor = Momentum1dFactor()
        gen = FactorGenerator(factor_instances=[factor])
        result = gen.run(market_df)
        assert "momentum_1d" in result.columns

    def test_multiple_sources(self, market_df):
        gen = FactorGenerator(
            builtin_names=["momentum_1d"],
            factor_instances=[Volatility20dFactor()],
        )
        result = gen.run(market_df)
        assert "momentum_1d" in result.columns
        assert "volatility_20d" in result.columns

    def test_result_has_date_column(self, market_df):
        gen = FactorGenerator(builtin_names=["momentum_1d"])
        result = gen.run(market_df)
        assert "date" in result.columns

    def test_list_builtins(self):
        result = FactorGenerator.list_builtins()
        assert "momentum_1d" in result
        assert isinstance(result["momentum_1d"], str)

    def test_formulas_with_formula_engine(self, market_df):
        gen = FactorGenerator(
            formulas=["(CLOSE - REF(CLOSE, 1)) / REF(CLOSE, 1)"],
            names=["mom1"],
        )
        result = gen.run(market_df)
        assert "mom1" in result.columns
