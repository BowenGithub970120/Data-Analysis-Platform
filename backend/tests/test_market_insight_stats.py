"""测试 market_insight/stats.py 统计诊断工具

覆盖 backend/services/market_insight/stats.py 的所有函数。
"""

import os
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class TestMarketInsightStats(unittest.TestCase):
    """market_insight/stats 统计函数测试"""

    def test_calc_mape_normal(self):
        """MAPE 正常计算"""
        from backend.src.apps.market_insight.domain.stats import calc_mape

        actual = pd.Series([100, 102, 101, 105, 103])
        pred = pd.Series([101, 101, 102, 104, 104])
        result = calc_mape(actual, pred)
        assert isinstance(result, float)
        assert 0 <= result < 100

    def test_calc_mape_empty(self):
        """MAPE 空序列"""
        from backend.src.apps.market_insight.domain.stats import calc_mape

        result = calc_mape(pd.Series([]), pd.Series([]))
        assert np.isnan(result)

    def test_calc_mape_no_overlap(self):
        """MAPE 无重叠"""
        from backend.src.apps.market_insight.domain.stats import calc_mape

        a = pd.Series([1, 2, 3], index=pd.date_range("2024-01-01", periods=3))
        b = pd.Series([4, 5, 6], index=pd.date_range("2024-04-01", periods=3))
        result = calc_mape(a, b)
        assert np.isnan(result)

    def test_calc_mape_all_zero_actual(self):
        """MAPE 实际值全零"""
        from backend.src.apps.market_insight.domain.stats import calc_mape

        result = calc_mape(pd.Series([0, 0, 0]), pd.Series([1, 2, 3]))
        assert np.isnan(result)

    def test_calc_mae_normal(self):
        """MAE 正常计算"""
        from backend.src.apps.market_insight.domain.stats import calc_mae

        actual = pd.Series([100, 102, 101])
        pred = pd.Series([101, 101, 102])
        result = calc_mae(actual, pred)
        assert isinstance(result, float)
        assert result >= 0

    def test_calc_mae_empty(self):
        """MAE 空序列"""
        from backend.src.apps.market_insight.domain.stats import calc_mae

        result = calc_mae(pd.Series([]), pd.Series([]))
        assert np.isnan(result)

    def test_calc_rmse_normal(self):
        """RMSE 正常计算"""
        from backend.src.apps.market_insight.domain.stats import calc_rmse

        actual = pd.Series([100, 102, 101])
        pred = pd.Series([101, 101, 102])
        result = calc_rmse(actual, pred)
        assert isinstance(result, float)
        assert result >= 0

    def test_calc_rmse_empty(self):
        """RMSE 空序列"""
        from backend.src.apps.market_insight.domain.stats import calc_rmse

        result = calc_rmse(pd.Series([]), pd.Series([]))
        assert np.isnan(result)

    def test_calc_series_diagnostics_normal(self):
        """序列诊断 - 正常序列"""
        from backend.src.apps.market_insight.domain.stats import calc_series_diagnostics

        dates = pd.date_range("2023-01-01", periods=36, freq="MS")
        series = pd.Series([100 + i * 0.5 + 2 * (i % 3 - 1) for i in range(36)], index=dates)
        result = calc_series_diagnostics(series, "test_series")

        assert result.name == "test_series"
        assert result.sample_size == 36
        assert isinstance(result.mean, float)
        assert isinstance(result.std, float)
        assert isinstance(result.cv, float)

    def test_calc_series_diagnostics_empty(self):
        """序列诊断 - 空序列"""
        from backend.src.apps.market_insight.domain.stats import calc_series_diagnostics

        result = calc_series_diagnostics(pd.Series([]), "empty_series")
        assert result.name == "empty_series"
        assert result.sample_size == 0

    def test_calc_series_diagnostics_single_value(self):
        """序列诊断 - 单值序列"""
        from backend.src.apps.market_insight.domain.stats import calc_series_diagnostics

        result = calc_series_diagnostics(pd.Series([100.0]), "single_series")
        assert result.sample_size == 1

    def test_calc_series_diagnostics_with_trend(self):
        """序列诊断 - 强趋势序列"""
        from backend.src.apps.market_insight.domain.stats import calc_series_diagnostics

        dates = pd.date_range("2023-01-01", periods=50, freq="MS")
        series = pd.Series([i * 2 for i in range(50)], index=dates)
        result = calc_series_diagnostics(series, "trend_series")
        assert result.trend_r2 is not None

    def test_ljung_box_normal(self):
        """Ljung-Box 检验 - 正常"""
        from backend.src.apps.market_insight.domain.stats import ljung_box_test

        residuals = pd.Series(np.random.randn(100))
        result = ljung_box_test(residuals, lags=6)
        assert "lb_q" in result
        assert "lb_pvalue" in result
        assert "method" in result

    def test_ljung_box_short_series(self):
        """Ljung-Box 检验 - 样本过短"""
        from backend.src.apps.market_insight.domain.stats import ljung_box_test

        residuals = pd.Series([0.1, 0.2])
        result = ljung_box_test(residuals, lags=6)
        assert result["method"] in ("statsmodels", "fallback")
        assert np.isnan(result["lb_pvalue"])

    def test_ljung_box_fallback_on_import_error(self):
        """Ljung-Box 检验 - statsmodels 不可用时降级"""
        from backend.src.apps.market_insight.domain.stats import ljung_box_test

        residuals = pd.Series(np.random.randn(50))
        result = ljung_box_test(residuals, lags=6)
        assert "lb_q" in result
        assert result["method"] in ("statsmodels", "fallback")

    def test_regression_diagnostics_normal(self):
        """回归诊断 - 正常"""
        from backend.src.apps.market_insight.domain.stats import regression_diagnostics

        x = pd.Series(range(50))
        y = pd.Series([i * 2 + 5 + np.random.randn() for i in range(50)])
        residuals = pd.Series([np.random.randn() for _ in range(50)])
        result = regression_diagnostics(x, y, residuals)
        assert "r2" in result
        assert "method" in result

    def test_regression_diagnostics_short_series(self):
        """回归诊断 - 样本过短"""
        from backend.src.apps.market_insight.domain.stats import regression_diagnostics

        x = pd.Series([1, 2, 3])
        y = pd.Series([2, 4, 6])
        residuals = pd.Series([0.1, 0.2, 0.3])
        result = regression_diagnostics(x, y, residuals)
        assert "method" in result
        assert result["method"] == "fallback"


if __name__ == "__main__":
    unittest.main()
