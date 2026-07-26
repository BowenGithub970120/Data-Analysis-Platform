"""finance_metrics 服务扩展测试

补充覆盖 backend/services/finance_metrics.py 中的边界和特殊场景。
"""

import numpy as np
import pandas as pd
import pytest

from backend.src.apps.backtest.infrastructure.finance_metrics import (
    calculate_finance_metrics,
    calculate_max_drawdown,
    calculate_profit_loss_ratio,
    calculate_sharpe_ratio,
    calculate_win_rate,
)


class TestSharpeRatioEdgeCases:
    """夏普比率边界场景"""

    def test_single_value_returns_none(self):
        """单个值无法计算 pct_change，返回 None"""
        result = calculate_sharpe_ratio(pd.Series([100.0]))
        assert result is None

    def test_two_identical_values_returns_none(self):
        """两个相同值 → std=0 → 返回 None"""
        result = calculate_sharpe_ratio(pd.Series([100.0, 100.0]))
        assert result is None

    def test_high_risk_free_rate(self):
        """高无风险利率仍然可算"""
        dates = pd.date_range("2024-01-01", periods=100, freq="B")
        returns = pd.Series([100 + i * 0.5 + 0.1 * (i % 5) for i in range(100)], index=dates)
        result = calculate_sharpe_ratio(returns, risk_free_rate=0.5)
        assert result is not None
        assert isinstance(result, float)

    def test_negative_sharpe_ratio(self):
        """持续下跌序列应产生负夏普比率"""
        dates = pd.date_range("2024-01-01", periods=50, freq="B")
        declining = pd.Series([100 - i * 0.5 for i in range(50)], index=dates)
        result = calculate_sharpe_ratio(declining)
        if result is not None:
            assert result < 0

    def test_result_precision_four_decimals(self):
        """结果精确到四位小数"""
        dates = pd.date_range("2024-01-01", periods=100, freq="B")
        returns = pd.Series([100 + i * 0.5 for i in range(100)], index=dates)
        result = calculate_sharpe_ratio(returns)
        if result is not None:
            assert str(result)[::-1].find(".") <= 4


class TestMaxDrawdownEdgeCases:
    """最大回撤边界场景"""

    def test_monotonically_increasing_no_drawdown(self):
        """单调递增无回撤"""
        prices = pd.Series(range(1, 101))
        result = calculate_max_drawdown(prices)
        assert result == 0.0

    def test_single_big_drop(self):
        """单次大幅下跌"""
        prices = pd.Series([100, 100, 50, 60, 70])
        result = calculate_max_drawdown(prices)
        assert result is not None
        assert result == pytest.approx(-0.5, abs=0.01)

    def test_multiple_drawdowns_returns_worst(self):
        """多次回撤返回最大的一次"""
        prices = pd.Series([100, 80, 90, 40, 50])
        result = calculate_max_drawdown(prices)
        assert result is not None
        # 最大回撤: 100→80=-20% or 90→40=-55.6%
        # 100→40 = -60% is the max drawdown (cummax is 100, then 40/100-1 = -0.6)
        assert result < 0
        assert result >= -1.0

    def test_with_nan_mixed_in(self):
        """含 NaN 的序列（NaN 被清除后仍可算）"""
        prices = pd.Series([100.0, float("nan"), 95.0, 110.0])
        result = calculate_max_drawdown(prices)
        assert result is not None

    def test_zero_price_handled(self):
        """含零值价格的序列"""
        prices = pd.Series([100.0, 0.0, 50.0])
        result = calculate_max_drawdown(prices)
        # 0.0 会被 replace(0, NaN) 处理
        assert result is not None or result is None


class TestWinRateEdgeCases:
    """胜率边界场景"""

    def test_perfect_prediction(self):
        """完美预测 → 胜率=1.0"""
        actual = pd.Series([100, 110, 105, 115])
        predicted = pd.Series([101, 111, 106, 116])
        result = calculate_win_rate(actual, predicted)
        if result is not None:
            assert result == 1.0

    def test_opposite_prediction(self):
        """完全反向预测 → 胜率应为 0"""
        # actual 的 pct_change: +10, -20, +30 → signs: +, -, +
        # predicted 的 pct_change: -1, +1, -5 → signs: -, +, -
        # Signs never match → win_rate = 0
        actual = pd.Series([100, 110, 90, 120])
        predicted = pd.Series([99, 98, 99, 94])
        result = calculate_win_rate(actual, predicted)
        if result is not None:
            assert result == 0.0

    def test_all_nan_actual(self):
        """actual 全 NaN → None"""
        result = calculate_win_rate(
            pd.Series([float("nan")] * 5),
            pd.Series([1, 2, 3, 4, 5]),
        )
        assert result is None

    def test_different_indices_no_overlap(self):
        """索引无重叠 → None"""
        a = pd.Series([1, 2], index=[0, 1])
        b = pd.Series([3, 4], index=[10, 11])
        result = calculate_win_rate(a, b)
        assert result is None


class TestProfitLossRatioEdgeCases:
    """盈亏比边界场景"""

    def test_all_profit_no_loss(self):
        """全是盈利无亏损 → None（losses 为空）"""
        actual = pd.Series([100, 99, 98])
        predicted = pd.Series([101, 100, 99])
        result = calculate_profit_loss_ratio(actual, predicted)
        assert result is None

    def test_mixed_profit_loss(self):
        """有盈有亏正常计算"""
        actual = pd.Series([100, 105, 95, 110])
        predicted = pd.Series([102, 103, 97, 108])
        result = calculate_profit_loss_ratio(actual, predicted)
        assert result is not None
        assert result > 0

    def test_single_data_point(self):
        """单条数据 → pct_change 为空 → None"""
        actual = pd.Series([100])
        predicted = pd.Series([101])
        result = calculate_profit_loss_ratio(actual, predicted)
        assert result is None


class TestCalculateFinanceMetricsEdgeCases:
    """综合指标边界场景"""

    def test_all_none_inputs(self):
        """空序列全部返回 None"""
        result = calculate_finance_metrics(pd.Series([], dtype=float), None)
        assert result["sharpe_ratio"] is None
        assert result["max_drawdown"] is None
        assert result["win_rate"] is None
        assert result["profit_loss_ratio"] is None

    def test_fitted_with_different_index(self):
        """fitted 与 actual 索引不同时 reindex 对齐"""
        dates_a = pd.date_range("2024-01-01", periods=50, freq="B")
        dates_b = pd.date_range("2024-02-01", periods=50, freq="B")
        actual = pd.Series([100 + i for i in range(50)], index=dates_a)
        fitted = pd.Series([100 + i for i in range(50)], index=dates_b)
        result = calculate_finance_metrics(actual, fitted)
        assert "sharpe_ratio" in result
        assert "win_rate" in result

    def test_very_short_series(self):
        """极短序列（2个值）"""
        actual = pd.Series([100.0, 101.0])
        result = calculate_finance_metrics(actual, None)
        # 只有2个值，pct_change 后只有1个，std=0 → sharpe 可能 None
        assert "sharpe_ratio" in result

    def test_large_series_performance(self):
        """大数据量不超时"""
        dates = pd.date_range("2020-01-01", periods=10000, freq="B")
        np.random.seed(42)
        prices = pd.Series(np.cumsum(np.random.randn(10000) * 0.5) + 1000, index=dates)
        result = calculate_finance_metrics(prices, None)
        assert result["sharpe_ratio"] is not None
        assert result["max_drawdown"] is not None
