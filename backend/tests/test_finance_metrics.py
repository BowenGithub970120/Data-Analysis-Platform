"""测试 finance_metrics.py 纯函数模块

覆盖 backend/services/finance_metrics.py 的所有计算函数。
"""

import os
import sys
import unittest

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.src.apps.backtest.infrastructure.finance_metrics import (
    calculate_finance_metrics,
    calculate_max_drawdown,
    calculate_profit_loss_ratio,
    calculate_sharpe_ratio,
    calculate_win_rate,
)


class TestFinanceMetrics(unittest.TestCase):
    """finance_metrics 纯函数测试"""

    def test_sharpe_ratio_normal(self):
        """正常收益率序列计算夏普比率"""
        dates = pd.date_range("2024-01-01", periods=252, freq="B")
        returns = pd.Series([0.001 * i + 0.0001 * (i % 3 - 1) for i in range(252)], index=dates)
        result = calculate_sharpe_ratio(returns)
        assert result is not None
        assert isinstance(result, float)
        assert -5 < result < 5  # 合理范围

    def test_sharpe_ratio_empty(self):
        """空序列返回 None"""
        result = calculate_sharpe_ratio(pd.Series([], dtype=float))
        assert result is None

    def test_sharpe_ratio_zero_std(self):
        """标准差为零返回 None"""
        result = calculate_sharpe_ratio(pd.Series([0.01] * 100))
        assert result is None

    def test_sharpe_ratio_all_nan(self):
        """全是 NaN 返回 None"""
        result = calculate_sharpe_ratio(pd.Series([float("nan")] * 50))
        assert result is None

    def test_max_drawdown_normal(self):
        """正常价格序列计算最大回撤"""
        prices = pd.Series([100, 105, 103, 110, 108, 95, 102, 108, 112, 110])
        result = calculate_max_drawdown(prices)
        assert result is not None
        assert isinstance(result, float)
        assert -1 < result < 0  # 最大回撤应为负数

    def test_max_drawdown_empty(self):
        """空序列返回 None"""
        result = calculate_max_drawdown(pd.Series([], dtype=float))
        assert result is None

    def test_max_drawdown_all_nan(self):
        """全是 NaN 返回 None"""
        result = calculate_max_drawdown(pd.Series([float("nan")] * 10))
        assert result is None

    def test_max_drawdown_constant(self):
        """常数价格返回 0.0（无回撤）"""
        result = calculate_max_drawdown(pd.Series([100.0] * 10))
        assert result == 0.0

    def test_win_rate_normal(self):
        """正常序列计算胜率"""
        actual = pd.Series([100, 101, 99, 102, 101, 100, 103, 102])
        predicted = pd.Series([100.5, 101.2, 99.5, 101.8, 100.5, 100.2, 102.5, 101.8])
        result = calculate_win_rate(actual, predicted)
        assert result is not None
        assert 0 <= result <= 1

    def test_win_rate_empty(self):
        """空序列返回 None"""
        result = calculate_win_rate(pd.Series([]), pd.Series([]))
        assert result is None

    def test_win_rate_no_overlap(self):
        """无重叠数据返回 None"""
        a = pd.Series([1, 2, 3], index=pd.date_range("2024-01-01", periods=3))
        b = pd.Series([4, 5, 6], index=pd.date_range("2024-04-01", periods=3))
        result = calculate_win_rate(a, b)
        assert result is None

    def test_profit_loss_ratio_normal(self):
        """正常序列计算盈亏比"""
        actual = pd.Series([100, 101, 99, 102, 101])
        predicted = pd.Series([100.5, 101.2, 99.5, 101.8, 100.5])
        result = calculate_profit_loss_ratio(actual, predicted)
        assert result is not None
        assert isinstance(result, float)
        assert result > 0

    def test_profit_loss_ratio_empty(self):
        """空序列返回 None"""
        result = calculate_profit_loss_ratio(pd.Series([]), pd.Series([]))
        assert result is None

    def test_profit_loss_ratio_all_loss(self):
        """全是亏损返回 None（分母为零）"""
        actual = pd.Series([100, 99, 98, 97, 96])
        predicted = pd.Series([101, 100, 99, 98, 97])  # 预测全错
        result = calculate_profit_loss_ratio(actual, predicted)
        assert result is None

    def test_calculate_finance_metrics_with_fitted(self):
        """综合指标计算（带拟合数据）"""
        dates = pd.date_range("2024-01-01", periods=100, freq="B")
        actual = pd.Series([100 + i * 0.5 + 0.1 * (i % 5) for i in range(100)], index=dates)
        fitted = pd.Series([100 + i * 0.48 + 0.1 * (i % 5) for i in range(100)], index=dates)
        result = calculate_finance_metrics(actual, fitted)
        assert "sharpe_ratio" in result
        assert "max_drawdown" in result
        assert "win_rate" in result
        assert "profit_loss_ratio" in result
        assert isinstance(result["sharpe_ratio"], float)
        assert isinstance(result["max_drawdown"], float)

    def test_calculate_finance_metrics_without_fitted(self):
        """综合指标计算（无拟合数据）"""
        dates = pd.date_range("2024-01-01", periods=100, freq="B")
        actual = pd.Series([100 + i * 0.5 for i in range(100)], index=dates)
        result = calculate_finance_metrics(actual, None)
        assert "sharpe_ratio" in result
        assert result["sharpe_ratio"] is not None

    def test_calculate_finance_metrics_empty(self):
        """空序列综合指标"""
        result = calculate_finance_metrics(pd.Series([]), None)
        assert result["sharpe_ratio"] is None
        assert result["max_drawdown"] is None


if __name__ == "__main__":
    unittest.main()
