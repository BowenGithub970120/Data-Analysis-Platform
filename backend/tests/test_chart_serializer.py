"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.analysis.chart_serializer — 图表序列化器
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.strategies.infrastructure.factor_engine.analysis.chart_serializer import (
    _date_to_str,
    serialize_group_return,
    serialize_ic_autocorr,
    serialize_ic_decay,
    serialize_ic_density,
    serialize_ic_sequential,
    serialize_stats_tables,
)


@pytest.fixture
def date_index():
    return pd.DatetimeIndex(pd.date_range("2024-01-01", periods=10))


@pytest.fixture
def str_index():
    return pd.Index(["2024-01-01", "2024-01-02", "2024-01-03"])


@pytest.fixture
def ic_df():
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=5),
            "ic": [0.05, 0.02, -0.01, 0.03, 0.04],
            "rank_ic": [0.04, 0.03, -0.02, 0.02, 0.05],
        }
    )


@pytest.fixture
def ic_series():
    np.random.seed(42)
    return pd.Series(np.random.normal(0.02, 0.05, 100))


@pytest.fixture
def df_pnl():
    df = pd.DataFrame(
        {
            "group1_pnl": [0.01, 0.02, 0.005, -0.01, 0.015],
            "group2_pnl": [0.005, 0.015, 0.01, -0.005, 0.01],
            "group1_pro": [0.005, 0.01, -0.005, -0.02, 0.005],
            "group2_pro": [0.0, 0.005, 0.0, -0.015, 0.0],
            "group_ls": [0.005, 0.005, -0.005, -0.005, 0.005],
            "group_ls_pro": [0.005, 0.005, -0.005, -0.005, 0.005],
        }
    )
    df.index = pd.date_range("2024-01-01", periods=5)
    return df


@pytest.fixture
def decay_df():
    return pd.DataFrame(
        {
            "lag": [1, 2, 3],
            "ic_mean": [0.05, 0.03, 0.01],
            "rank_ic_mean": [0.04, 0.025, 0.01],
            "ic_std": [0.1, 0.09, 0.08],
            "rank_ic_std": [0.09, 0.08, 0.07],
        }
    )


class TestDateToStr:
    def test_datetime_index(self, date_index):
        result = _date_to_str(date_index)
        assert result == [
            "2024-01-01",
            "2024-01-02",
            "2024-01-03",
            "2024-01-04",
            "2024-01-05",
            "2024-01-06",
            "2024-01-07",
            "2024-01-08",
            "2024-01-09",
            "2024-01-10",
        ]

    def test_string_index(self, str_index):
        result = _date_to_str(str_index)
        assert result == ["2024-01-01", "2024-01-02", "2024-01-03"]


class TestSerializeGroupReturn:
    def test_cumsum_mode(self, df_pnl):
        result = serialize_group_return(df_pnl, group_cnt=2, chart_type="cumsum")
        assert "dates" in result
        assert "abs_return" in result
        assert "excess_return" in result
        assert "分组1" in result["abs_return"]
        assert "多空组合" in result["abs_return"]

    def test_daily_mode(self, df_pnl):
        result = serialize_group_return(df_pnl, group_cnt=2, chart_type="daily")
        assert "dates" in result

    def test_empty_df(self):
        result = serialize_group_return(pd.DataFrame())
        assert result == {}


class TestSerializeICSequential:
    def test_basic(self, ic_df):
        result = serialize_ic_sequential(ic_df)
        assert "dates" in result
        assert "ic" in result
        assert "rank_ic" in result
        assert "cum_ic" in result
        assert len(result["ic"]) == 5

    def test_empty(self):
        result = serialize_ic_sequential(pd.DataFrame())
        assert result == {}

    def test_nan_filled(self):
        df = pd.DataFrame(
            {
                "date": pd.date_range("2024-01-01", periods=3),
                "ic": [0.05, np.nan, 0.03],
                "rank_ic": [np.nan, 0.04, 0.02],
            }
        )
        result = serialize_ic_sequential(df)
        assert result["ic"] == [0.05, 0.0, 0.03]
        assert result["rank_ic"] == [0.0, 0.04, 0.02]


class TestSerializeICDensity:
    def test_basic(self, ic_series):
        result = serialize_ic_density(ic_series, bins=10)
        assert "counts" in result
        assert "bins_center" in result
        assert "mean" in result
        assert "std" in result

    def test_small_series(self):
        result = serialize_ic_density(pd.Series([1, 2, 3]))
        assert result == {}

    def test_without_scipy(self, ic_series):
        result = serialize_ic_density(ic_series)
        assert "normal_x" in result


class TestSerializeICDecay:
    def test_basic(self, decay_df):
        result = serialize_ic_decay(decay_df)
        assert result["lags"] == [1, 2, 3]
        assert result["ic_mean"] == [0.05, 0.03, 0.01]

    def test_empty(self):
        assert serialize_ic_decay(pd.DataFrame()) == {}


class TestSerializeICAutocorr:
    def test_basic(self):
        acf_result = {
            "acf": [1.0, 0.5, 0.2],
            "confint": [[-0.2, 0.2], [-0.2, 0.2], [-0.2, 0.2]],
        }
        result = serialize_ic_autocorr(acf_result)
        assert result["acf"] == [1.0, 0.5, 0.2]
        assert result["confint_lower"] == [-0.2, -0.2, -0.2]

    def test_empty_confint(self):
        result = serialize_ic_autocorr({"acf": [1.0, 0.3], "confint": []})
        assert result["confint_lower"] == []


class TestSerializeStatsTables:
    def test_basic(self):
        group_stats = pd.DataFrame(
            {
                "name": ["分组1", "分组2"],
                "年化收益率": [0.15, 0.10],
            }
        ).set_index("name")
        ic_summary = {"IC_mean": 0.05}

        result = serialize_stats_tables(group_stats, ic_summary, "test_factor")
        assert result["factor_name"] == "test_factor"
        assert "group_stats" in result
        assert "ic_summary" in result
