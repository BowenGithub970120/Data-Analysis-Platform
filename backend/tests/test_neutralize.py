"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.preprocess.neutralize — 因子中性化
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def factor_df():
    np.random.seed(42)
    n = 30
    return pd.DataFrame(
        {
            "date": ["2024-01-01"] * 10 + ["2024-01-02"] * 10 + ["2024-01-03"] * 10,
            "symbol": ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"] * 3,
            "factor_x": np.random.randn(n),
            "factor_y": np.random.randn(n),
            "total_mv": np.random.uniform(1e6, 1e9, n),
            "industry": ["Fin", "Tech", "Fin", "Tech", "Fin", "Tech", "Health", "Health", "Fin", "Tech"] * 3,
        }
    )


class TestMarketValueNeutralization:
    def test_missing_date_column(self, factor_df):
        from backend.src.apps.strategies.infrastructure.factor_engine.preprocess.neutralize import (
            market_value_neutralization,
        )

        df_no_date = factor_df.drop(columns=["date"])
        result = market_value_neutralization(df_no_date, ["factor_x"])
        pd.testing.assert_frame_equal(result, df_no_date)

    def test_missing_market_cap_column(self, factor_df):
        from backend.src.apps.strategies.infrastructure.factor_engine.preprocess.neutralize import (
            market_value_neutralization,
        )

        df_no_mv = factor_df.drop(columns=["total_mv"])
        result = market_value_neutralization(df_no_mv, ["factor_x"])
        pd.testing.assert_frame_equal(result, df_no_mv)


class TestIndustryNeutralization:
    def test_missing_industry_column(self, factor_df):
        from backend.src.apps.strategies.infrastructure.factor_engine.preprocess.neutralize import (
            industry_neutralization,
        )

        df_no_ind = factor_df.drop(columns=["industry"])
        result = industry_neutralization(df_no_ind, ["factor_x"])
        pd.testing.assert_frame_equal(result, df_no_ind)

    def test_missing_date_column(self, factor_df):
        from backend.src.apps.strategies.infrastructure.factor_engine.preprocess.neutralize import (
            industry_neutralization,
        )

        df_no_date = factor_df.drop(columns=["date"])
        result = industry_neutralization(df_no_date, ["factor_x"])
        pd.testing.assert_frame_equal(result, df_no_date)


class TestBarraNeutralization:
    def test_empty_barra_factors_returns_df(self, factor_df):
        from backend.src.apps.strategies.infrastructure.factor_engine.preprocess.neutralize import barra_neutralization

        result = barra_neutralization(factor_df, ["factor_x"], barra_factor_cols=[])
        pd.testing.assert_frame_equal(result, factor_df)

    def test_none_barra_factors_returns_df(self, factor_df):
        from backend.src.apps.strategies.infrastructure.factor_engine.preprocess.neutralize import barra_neutralization

        result = barra_neutralization(factor_df, ["factor_x"])
        pd.testing.assert_frame_equal(result, factor_df)

    def test_missing_date_column(self, factor_df):
        from backend.src.apps.strategies.infrastructure.factor_engine.preprocess.neutralize import barra_neutralization

        df_no_date = factor_df.drop(columns=["date"])
        result = barra_neutralization(df_no_date, ["factor_x"], barra_factor_cols=["total_mv"])
        pd.testing.assert_frame_equal(result, df_no_date)
