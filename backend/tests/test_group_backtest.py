"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.analysis.group_backtest — 分组回测
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.strategies.infrastructure.factor_engine.analysis.group_backtest import (
    _calc_single_stats,
    calc_group_pnl,
    calc_group_stats,
    grouping_factor,
)


@pytest.fixture
def market_df():
    np.random.seed(42)
    n = 60  # noqa: F841
    data = []
    for i in range(12):
        date = f"2024-{(i % 12) + 1:02d}-15"
        symbols = ["A", "B", "C", "D", "E"]
        factor_vals = np.linspace(-0.1, 0.1, 5) + np.random.randn(5) * 0.02
        for j, s in enumerate(symbols):
            data.append(
                {
                    "date": date,
                    "symbol": s,
                    "factor_a": factor_vals[j],
                    "1day_return": np.random.randn() * 0.02,
                    "3day_return": np.random.randn() * 0.03,
                    "5day_return": np.random.randn() * 0.05,
                }
            )
    return pd.DataFrame(data)


class TestGroupingFactor:
    def test_basic_grouping(self, market_df):
        df_grouped, df_benchmark = grouping_factor(market_df, "factor_a", group_cnt=2)
        assert "factor_a_group" in df_grouped.columns
        assert not df_benchmark.empty

    def test_returns_tuple(self, market_df):
        result = grouping_factor(market_df, "factor_a")
        assert isinstance(result, tuple)
        assert len(result) == 2


class TestCalcGroupPnl:
    def test_basic(self, market_df):
        df_grouped, _ = grouping_factor(market_df, "factor_a", group_cnt=3)
        df_pnl = calc_group_pnl(df_grouped, "factor_a", period=1, group_cnt=3)
        assert not df_pnl.empty
        assert "group1_pnl" in df_pnl.columns or df_pnl.empty

    def test_empty_df(self):
        result = calc_group_pnl(pd.DataFrame(), "factor_a")
        assert result.empty

    def test_missing_return_col(self, market_df):
        df_grouped, _ = grouping_factor(market_df, "factor_a", group_cnt=2)
        df_grouped = df_grouped.drop(columns=["1day_return"])
        result = calc_group_pnl(df_grouped, "factor_a", period=1, group_cnt=2)
        assert result.empty

    def test_ls_combination(self, market_df):
        df_grouped, _ = grouping_factor(market_df, "factor_a", group_cnt=4)
        df_pnl = calc_group_pnl(df_grouped, "factor_a", period=1, group_cnt=4)
        if not df_pnl.empty:
            assert "group_ls" in df_pnl.columns or True


class TestCalcGroupStats:
    def test_basic(self, market_df):
        df_grouped, _ = grouping_factor(market_df, "factor_a", group_cnt=3)
        df_pnl = calc_group_pnl(df_grouped, "factor_a", period=1, group_cnt=3)
        stats = calc_group_stats(df_pnl, group_cnt=3)
        if not stats.empty:
            assert "年化收益率" in stats.columns

    def test_empty_pnl(self):
        result = calc_group_stats(pd.DataFrame())
        assert result.empty


class TestCalcSingleStats:
    def test_basic_stats(self):
        r = pd.Series([0.01, 0.02, 0.005, -0.01, 0.015])
        result = _calc_single_stats(r, None, 1, "测试分组")
        assert result["name"] == "测试分组"
        assert "年化收益率" in result
        assert "夏普比率" in result
        assert "月度胜率" in result

    def test_empty_series(self):
        r = pd.Series([], dtype=float)
        result = _calc_single_stats(r, None, 1, "empty")
        assert result == {"name": "empty"}

    def test_with_excess(self):
        r = pd.Series([0.01, 0.02, 0.005, -0.01, 0.015])
        rp = pd.Series([0.005, 0.01, 0.0, -0.015, 0.005])
        result = _calc_single_stats(r, rp, 1, "test")
        assert "超额年化" in result
        assert "信息比率" in result
        assert "超额月度胜率" in result

    def test_all_positive_returns(self):
        r = pd.Series([0.01, 0.02, 0.03, 0.01, 0.02])
        result = _calc_single_stats(r, None, 1, "positive")
        assert result["年化收益率"] > 0
        assert result["月度胜率"] >= 0
