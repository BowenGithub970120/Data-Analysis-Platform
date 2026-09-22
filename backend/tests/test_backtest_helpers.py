"""
测试 backend.src.shared.common.backtest_helpers — 回测工具函数
"""

from __future__ import annotations

import math

from backend.src.shared.common.backtest_helpers import history_to_number, parse_summary_metric


class TestParseSummaryMetric:
    def test_valid_float_value(self):
        summary = {"sharpe_ratio": 1.5}
        assert parse_summary_metric(summary, "sharpe_ratio") == 1.5

    def test_valid_int_value(self):
        summary = {"total_trades": 42}
        assert parse_summary_metric(summary, "total_trades") == 42.0

    def test_percentage_string(self):
        summary = {"return": "15.5%"}
        assert parse_summary_metric(summary, "return") == 15.5

    def test_comma_separated_string(self):
        summary = {"volume": "1,234,567"}
        assert parse_summary_metric(summary, "volume") == 1234567.0

    def test_empty_string(self):
        summary = {"metric": ""}
        result = parse_summary_metric(summary, "metric")
        # empty string cleaned becomes "" → float("") raises ValueError → None
        assert result is None

    def test_non_numeric_string(self):
        summary = {"metric": "N/A"}
        assert parse_summary_metric(summary, "metric") is None

    def test_missing_key(self):
        summary = {"other": 1}
        assert parse_summary_metric(summary, "missing") is None

    def test_none_summary(self):
        assert parse_summary_metric(None, "any") is None

    def test_none_value(self):
        summary = {"key": None}
        assert parse_summary_metric(summary, "key") is None


class TestHistoryToNumber:
    def test_int_value(self):
        assert history_to_number(42) == 42.0

    def test_float_value(self):
        assert history_to_number(3.14) == 3.14

    def test_bool_value(self):
        assert history_to_number(True) == 1.0
        assert history_to_number(False) == 0.0

    def test_none_returns_zero(self):
        assert history_to_number(None) == 0.0

    def test_nan_returns_zero(self):
        assert history_to_number(float("nan")) == 0.0

    def test_inf_returns_zero(self):
        assert history_to_number(float("inf")) == 0.0
        assert history_to_number(float("-inf")) == 0.0

    def test_percentage_string(self):
        result = history_to_number("15.5%")
        assert math.isclose(result, 15.5)

    def test_comma_string(self):
        result = history_to_number("1,234.56")
        assert math.isclose(result, 1234.56)

    def test_non_numeric_string(self):
        assert history_to_number("abc") == 0.0

    def test_empty_string(self):
        assert history_to_number("") == 0.0

    def test_unexpected_type(self):
        assert history_to_number({"key": "val"}) == 0.0
        assert history_to_number([1, 2, 3]) == 0.0
