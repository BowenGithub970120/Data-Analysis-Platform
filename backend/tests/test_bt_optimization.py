"""optimization_constraints, optimization_metrics 模块测试。

从 test_backtrader_misc_boost.py 拆分而来（原文件 2489 行，按功能模块拆分）。
"""

import logging

import pytest

logger = logging.getLogger(__name__)


# --- optimization_constraints.py ---


class TestBuildDefaultConstraints:
    def test_fast_slow_period(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            build_default_constraints,
        )

        grid = {"fast_period": [5, 10], "slow_period": [20, 30]}
        constraints = build_default_constraints(grid)
        assert len(constraints) == 1
        assert constraints[0]["type"] == "lt"
        assert constraints[0]["left"] == "fast_period"
        assert constraints[0]["right"] == "slow_period"

    def test_entry_exit_period(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            build_default_constraints,
        )

        grid = {"entry_period": [20], "exit_period": [10]}
        constraints = build_default_constraints(grid)
        assert any(c["type"] == "gt" and c["left"] == "entry_period" for c in constraints)

    def test_no_constraints(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            build_default_constraints,
        )

        constraints = build_default_constraints({"period": [10, 20]})
        assert constraints == []


class TestEvaluateConstraint:
    def test_lt_constraint(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            evaluate_constraint,
        )

        c = {"type": "lt", "left": "a", "right": "b"}
        assert evaluate_constraint({"a": 5, "b": 10}, c) is True
        assert evaluate_constraint({"a": 15, "b": 10}, c) is False

    def test_gt_constraint(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            evaluate_constraint,
        )

        c = {"type": "gt", "left": "entry_period", "right": "exit_period"}
        assert evaluate_constraint({"entry_period": 20, "exit_period": 10}, c) is True
        assert evaluate_constraint({"entry_period": 5, "exit_period": 10}, c) is False

    def test_lte_constraint(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            evaluate_constraint,
        )

        c = {"type": "lte", "left": "a", "right": "b"}
        assert evaluate_constraint({"a": 10, "b": 10}, c) is True
        assert evaluate_constraint({"a": 11, "b": 10}, c) is False

    def test_gte_constraint(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            evaluate_constraint,
        )

        c = {"type": "gte", "left": "a", "right": "b"}
        assert evaluate_constraint({"a": 10, "b": 10}, c) is True
        assert evaluate_constraint({"a": 9, "b": 10}, c) is False

    def test_requires_constraint(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            evaluate_constraint,
        )

        c = {"type": "requires", "if": "use_stop", "equals": True, "requires": "stop_loss"}
        assert evaluate_constraint({"use_stop": False, "stop_loss": None}, c) is True
        assert evaluate_constraint({"use_stop": True, "stop_loss": 0.05}, c) is True
        assert evaluate_constraint({"use_stop": True, "stop_loss": None}, c) is False

    def test_none_values_pass_numeric(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            evaluate_constraint,
        )

        c = {"type": "lt", "left": "a", "right": "b"}
        assert evaluate_constraint({"a": None, "b": 10}, c) is True

    def test_string_numbers(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            evaluate_constraint,
        )

        c = {"type": "lt", "left": "a", "right": "b"}
        assert evaluate_constraint({"a": "5", "b": "10"}, c) is True

    def test_unknown_type_always_passes(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            evaluate_constraint,
        )

        assert evaluate_constraint({"a": 1}, {"type": "unknown"}) is True


class TestFilterCombinations:
    def test_filters_correctly(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            filter_combinations,
        )

        combos = [
            {"fast": 5, "slow": 20},
            {"fast": 15, "slow": 10},
            {"fast": 5, "slow": 30},
        ]
        constraints = [{"type": "lt", "left": "fast", "right": "slow"}]
        accepted, filtered = filter_combinations(combos, constraints)
        assert len(accepted) == 2
        assert filtered == 1

    def test_all_accepted(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            filter_combinations,
        )

        combos = [{"a": 1}, {"a": 2}]
        accepted, filtered = filter_combinations(combos, [])
        assert len(accepted) == 2
        assert filtered == 0


# --- optimization_metrics.py ---


class TestParseMetricValue:
    def test_none(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import parse_metric_value

        assert parse_metric_value(None) is None

    def test_bool(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import parse_metric_value

        assert parse_metric_value(True) is None
        assert parse_metric_value(False) is None

    def test_int_float(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import parse_metric_value

        assert parse_metric_value(42) == 42.0
        assert parse_metric_value(3.14) == 3.14

    def test_percentage_string(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import parse_metric_value

        assert parse_metric_value("15.5%") == 15.5
        assert parse_metric_value("1,000") == 1000.0

    def test_currency_string(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import parse_metric_value

        assert parse_metric_value("¥100") == 100.0

    def test_empty_string(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import parse_metric_value

        assert parse_metric_value("") is None

    def test_invalid_string(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import parse_metric_value

        assert parse_metric_value("abc") is None


class TestNormalizeSummaryMetrics:
    def test_normalizes_percentage_values(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import (
            normalize_summary_metrics,
        )

        summary = {"total_return": "15.5%", "max_drawdown": "5.2%"}
        result = normalize_summary_metrics(summary)
        assert result["total_return"] == pytest.approx(0.155)
        assert result["max_drawdown"] == pytest.approx(0.052)

    def test_keeps_decimal_values(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import (
            normalize_summary_metrics,
        )

        summary = {"total_return": 0.15, "max_drawdown": 0.05}
        result = normalize_summary_metrics(summary)
        assert result["total_return"] == 0.15
        assert result["max_drawdown"] == 0.05

    def test_calculates_calmar(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import (
            normalize_summary_metrics,
        )

        summary = {"annual_return": 0.15, "max_drawdown": 0.05}
        result = normalize_summary_metrics(summary)
        assert result["calmar_ratio"] == pytest.approx(3.0)

    def test_calmar_zero_drawdown(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import (
            normalize_summary_metrics,
        )

        summary = {"annual_return": 0.15, "max_drawdown": 0}
        result = normalize_summary_metrics(summary)
        assert result["calmar_ratio"] is None

    def test_none_summary(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import (
            normalize_summary_metrics,
        )

        result = normalize_summary_metrics(None)
        assert result["total_return"] is None

    def test_win_rate_normalization(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import (
            normalize_summary_metrics,
        )

        summary = {"win_rate": "60%"}
        result = normalize_summary_metrics(summary)
        assert result["win_rate"] == pytest.approx(0.60)


class TestSortKey:
    def test_max_objective_none(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import sort_key

        assert sort_key({"objective": None}, "sharpe_ratio") == float("-inf")

    def test_min_objective_none(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import sort_key

        assert sort_key({"objective": None}, "max_drawdown") == float("inf")

    def test_with_value(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import sort_key

        assert sort_key({"objective": 1.5}, "sharpe_ratio") == 1.5


class TestShouldReverseSort:
    def test_max_metric(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import should_reverse_sort

        assert should_reverse_sort("sharpe_ratio") is True

    def test_min_metric(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import should_reverse_sort

        assert should_reverse_sort("max_drawdown") is False

    def test_unknown_metric(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_metrics import should_reverse_sort

        assert should_reverse_sort("unknown_metric") is True
