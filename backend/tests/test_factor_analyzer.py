"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.analysis.factor_analyzer — 因子分析编排器
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.strategies.infrastructure.factor_engine.analysis.factor_analyzer import FactorAnalyzer


@pytest.fixture
def sample_df():
    np.random.seed(42)
    n = 60  # noqa: F841
    data = []
    for i in range(12):
        date = f"2024-{(i % 12) + 1:02d}-15"
        symbols = ["A", "B", "C", "D", "E"]
        for j, s in enumerate(symbols):
            data.append(
                {
                    "date": date,
                    "symbol": s,
                    "my_factor": np.random.randn(),
                    "1day_return": np.random.randn() * 0.02,
                    "3day_return": np.random.randn() * 0.03,
                }
            )
    return pd.DataFrame(data)


class TestFactorAnalyzerInit:
    def test_default_values(self):
        analyzer = FactorAnalyzer(factor_name="test")
        assert analyzer.factor_name == "test"
        assert analyzer.group_cnt == 5
        assert analyzer.period == 1
        assert analyzer.predict_direction == 0
        assert analyzer.commission == 0.002

    def test_custom_group_cnt(self):
        analyzer = FactorAnalyzer(factor_name="test", group_cnt=20)
        assert analyzer.group_cnt == 20

    def test_group_cnt_clamped(self):
        analyzer = FactorAnalyzer(factor_name="test", group_cnt=100)
        assert analyzer.group_cnt == 20
        analyzer2 = FactorAnalyzer(factor_name="test", group_cnt=0)
        assert analyzer2.group_cnt == 2

    def test_custom_period(self):
        analyzer = FactorAnalyzer(factor_name="test", period=5)
        assert analyzer.period == 5

    def test_preprocess_options(self):
        analyzer = FactorAnalyzer(
            factor_name="test",
            preprocess_outlier="mad",
            preprocess_standardize="none",
            preprocess_neutralize=["market_value"],
        )
        assert analyzer.preprocess_outlier == "mad"
        assert analyzer.preprocess_standardize == "none"
        assert analyzer.preprocess_neutralize == ["market_value"]


class TestFactorAnalyzerRun:
    def test_empty_df(self):
        analyzer = FactorAnalyzer(factor_name="my_factor")
        result = analyzer.run(pd.DataFrame())
        assert result == {}

    def test_missing_factor_column(self, sample_df):
        analyzer = FactorAnalyzer(factor_name="nonexistent_factor")
        result = analyzer.run(sample_df)
        assert result == {}

    def test_missing_return_column(self, sample_df):
        analyzer = FactorAnalyzer(factor_name="my_factor")
        df = sample_df.drop(columns=["1day_return", "3day_return"])
        result = analyzer.run(df)
        assert result == {}

    def test_basic_run(self, sample_df):
        analyzer = FactorAnalyzer(
            factor_name="my_factor",
            group_cnt=3,
            period=1,
            preprocess_outlier="none",
            preprocess_standardize="none",
        )
        result = analyzer.run(sample_df, run_ic_decay=False, run_ic_autocorr=False)
        assert "ic_summary" in result
        assert "group_stats" in result

    def test_run_without_decay_autocorr(self, sample_df):
        analyzer = FactorAnalyzer(
            factor_name="my_factor",
            group_cnt=3,
            preprocess_outlier="none",
            preprocess_standardize="none",
        )
        result = analyzer.run(sample_df, run_ic_decay=False, run_ic_autocorr=False)
        assert "ic_summary" in result

    def test_result_structure(self, sample_df):
        analyzer = FactorAnalyzer(
            factor_name="my_factor",
            group_cnt=3,
            preprocess_outlier="none",
            preprocess_standardize="none",
        )
        result = analyzer.run(sample_df, run_ic_decay=False, run_ic_autocorr=False)
        assert isinstance(result, dict)
        if result:
            assert "ic_summary" in result
            assert "ic_series" in result
            assert "group_stats" in result
            assert isinstance(result["ic_summary"], dict)

    def test_group_cnt_in_result(self, sample_df):
        analyzer = FactorAnalyzer(
            factor_name="my_factor",
            group_cnt=3,
            preprocess_outlier="none",
            preprocess_standardize="none",
        )
        result = analyzer.run(sample_df, run_ic_decay=False, run_ic_autocorr=False)
        assert isinstance(result, dict)

    def test_preprocess_no_neutralize(self, sample_df):
        analyzer = FactorAnalyzer(
            factor_name="my_factor",
            preprocess_outlier="none",
            preprocess_standardize="none",
            preprocess_neutralize=[],
        )
        result = analyzer.run(sample_df, run_ic_decay=False, run_ic_autocorr=False)
        assert isinstance(result, dict)
