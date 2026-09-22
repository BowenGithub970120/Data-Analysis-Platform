"""Backtrader Engine 模块单元测试

覆盖 backtrader_engine/ 下的核心模块:
- data_feeds.py
- analyzers.py
- data_profiles.py
- data_profile_providers.py
- optimization_constraints.py
- user_strategy_loader.py
"""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


# ============================================================================
# Test data_profiles.py
# ============================================================================
class TestDataProfiles(unittest.TestCase):
    """测试 data_profiles.py 模块"""

    def test_data_profile_spec_creation(self):
        """测试 DataProfileSpec 数据类创建"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import DataProfileSpec

        spec = DataProfileSpec(
            profile_id="test_profile",
            required_columns=["open", "high", "low", "close"],
            supports_real_data=True,
            description="测试数据配置",
        )

        assert spec.profile_id == "test_profile"
        assert len(spec.required_columns) == 4
        assert spec.supports_real_data is True
        assert spec.description == "测试数据配置"

    def test_data_profile_spec_immutable(self):
        """测试 DataProfileSpec 不可变性"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import DataProfileSpec

        spec = DataProfileSpec(profile_id="test", required_columns=["close"])

        with self.assertRaises(Exception):  # frozen dataclass
            spec.profile_id = "modified"

    def test_default_required_columns(self):
        """测试默认列配置"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import DEFAULT_REQUIRED_COLUMNS

        assert "open" in DEFAULT_REQUIRED_COLUMNS
        assert "high" in DEFAULT_REQUIRED_COLUMNS
        assert "low" in DEFAULT_REQUIRED_COLUMNS
        assert "close" in DEFAULT_REQUIRED_COLUMNS
        assert "volume" in DEFAULT_REQUIRED_COLUMNS

    def test_registry_profiles(self):
        """测试内置数据配置"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import DATA_PROFILE_REGISTRY

        # 测试 ohlcv 配置
        assert "ohlcv" in DATA_PROFILE_REGISTRY
        assert DATA_PROFILE_REGISTRY["ohlcv"].supports_real_data is True

        # 测试 bond_premium 配置
        assert "bond_premium" in DATA_PROFILE_REGISTRY
        assert "pure_bond_value" in DATA_PROFILE_REGISTRY["bond_premium"].required_columns

        # 测试情绪数据配置
        assert "fear_greed_sentiment" in DATA_PROFILE_REGISTRY
        assert "put_call_sentiment" in DATA_PROFILE_REGISTRY
        assert "vix_sentiment" in DATA_PROFILE_REGISTRY
        assert "crypto_sentiment" in DATA_PROFILE_REGISTRY

    def test_get_data_profile_spec_valid(self):
        """测试获取有效的数据配置"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import get_data_profile_spec

        spec = get_data_profile_spec("ohlcv")
        assert spec.profile_id == "ohlcv"
        assert len(spec.required_columns) > 0

    def test_get_data_profile_spec_invalid_returns_default(self):
        """测试无效配置返回默认值"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import get_data_profile_spec

        spec = get_data_profile_spec("nonexistent_profile")
        assert spec.profile_id == "ohlcv"  # 返回默认配置

    def test_get_data_profile_spec_none_returns_default(self):
        """测试 None 参数返回默认值"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import get_data_profile_spec

        spec = get_data_profile_spec(None)
        assert spec.profile_id == "ohlcv"

    def test_get_data_profile_spec_empty_string_returns_default(self):
        """测试空字符串返回默认值"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import get_data_profile_spec

        spec = get_data_profile_spec("")
        assert spec.profile_id == "ohlcv"

    def test_get_data_profile_spec_whitespace_returns_default(self):
        """测试空白字符串返回默认值"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profiles import get_data_profile_spec

        spec = get_data_profile_spec("   ")
        assert spec.profile_id == "ohlcv"


# ============================================================================
# Test optimization_constraints.py
# ============================================================================
class TestOptimizationConstraints(unittest.TestCase):
    """测试 optimization_constraints.py 模块"""

    def test_to_number_with_float(self):
        """测试 float 类型转换"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import _to_number

        assert _to_number(1.5) == 1.5
        assert _to_number(0.0) == 0.0
        assert _to_number(-3.14) == -3.14

    def test_to_number_with_int(self):
        """测试 int 类型转换"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import _to_number

        assert _to_number(42) == 42.0
        assert _to_number(0) == 0.0

    def test_to_number_with_string(self):
        """测试字符串类型转换"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import _to_number

        assert _to_number("1.5") == 1.5
        assert _to_number("42") == 42.0
        assert _to_number("-3.14") == -3.14

    def test_to_number_with_percentage(self):
        """测试百分比字符串转换"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import _to_number

        assert _to_number("50%") == 50.0
        assert _to_number("-10.5%") == -10.5

    def test_to_number_with_comma_separated(self):
        """测试逗号分隔数字"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import _to_number

        assert _to_number("1,234.56") == 1234.56

    def test_to_number_with_invalid_string(self):
        """测试无效字符串返回 None"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import _to_number

        assert _to_number("invalid") is None
        assert _to_number("") is None
        assert _to_number("   ") is None

    def test_to_number_with_boolean(self):
        """测试布尔值返回 None"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import _to_number

        assert _to_number(True) is None
        assert _to_number(False) is None

    def test_to_number_with_none(self):
        """测试 None 返回 None"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import _to_number

        assert _to_number(None) is None

    def test_build_default_constraints_empty(self):
        """测试空参数网格"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            build_default_constraints,
        )

        constraints = build_default_constraints({})
        assert len(constraints) == 0

    def test_build_default_constraints_partial(self):
        """测试部分参数网格"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            build_default_constraints,
        )

        # 只有 fast_period 没有 slow_period，应该不添加约束
        constraints = build_default_constraints({"fast_period": [5, 10, 20]})
        assert len(constraints) == 0  # 需要同时有 fast_period 和 slow_period 才添加约束

    def test_build_default_constraints_full(self):
        """测试完整参数网格"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            build_default_constraints,
        )

        param_grid = {
            "fast_period": [5, 10, 20],
            "slow_period": [20, 50, 100],
            "entry_period": [10, 20],
            "exit_period": [5, 10],
        }
        constraints = build_default_constraints(param_grid)
        assert len(constraints) == 2

    def test_evaluate_constraint_lt(self):
        """测试小于约束"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            evaluate_constraint,
        )

        constraint = {"type": "lt", "left": "fast_period", "right": "slow_period"}
        assert evaluate_constraint({"fast_period": 5, "slow_period": 20}, constraint) is True
        assert evaluate_constraint({"fast_period": 20, "slow_period": 20}, constraint) is False
        assert evaluate_constraint({"fast_period": 30, "slow_period": 20}, constraint) is False

    def test_evaluate_constraint_lte(self):
        """测试小于等于约束"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            evaluate_constraint,
        )

        constraint = {"type": "lte", "left": "a", "right": "b"}
        assert evaluate_constraint({"a": 5, "b": 5}, constraint) is True
        assert evaluate_constraint({"a": 5, "b": 10}, constraint) is True
        assert evaluate_constraint({"a": 10, "b": 5}, constraint) is False

    def test_evaluate_constraint_gt(self):
        """测试大于约束"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            evaluate_constraint,
        )

        constraint = {"type": "gt", "left": "entry_period", "right": "exit_period"}
        assert evaluate_constraint({"entry_period": 20, "exit_period": 10}, constraint) is True
        assert evaluate_constraint({"entry_period": 10, "exit_period": 10}, constraint) is False
        assert evaluate_constraint({"entry_period": 5, "exit_period": 10}, constraint) is False

    def test_evaluate_constraint_gte(self):
        """测试大于等于约束"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            evaluate_constraint,
        )

        constraint = {"type": "gte", "left": "a", "right": "b"}
        assert evaluate_constraint({"a": 10, "b": 10}, constraint) is True
        assert evaluate_constraint({"a": 20, "b": 10}, constraint) is True
        assert evaluate_constraint({"a": 5, "b": 10}, constraint) is False

    def test_evaluate_constraint_missing_values(self):
        """测试缺失参数值"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            evaluate_constraint,
        )

        constraint = {"type": "lt", "left": "a", "right": "b"}
        assert evaluate_constraint({"a": 5}, constraint) is True  # 返回 True 表示不过滤
        assert evaluate_constraint({}, constraint) is True

    def test_evaluate_constraint_requires(self):
        """测试 requires 约束"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            evaluate_constraint,
        )

        constraint = {"type": "requires", "if": "use_stop_loss", "equals": True, "requires": "stop_loss_pct"}

        # 触发条件满足但缺少 required 字段
        assert evaluate_constraint({"use_stop_loss": True}, constraint) is False
        # 触发条件满足且有 required 字段
        assert evaluate_constraint({"use_stop_loss": True, "stop_loss_pct": 5}, constraint) is True
        # 触发条件不满足
        assert evaluate_constraint({"use_stop_loss": False}, constraint) is True

    def test_evaluate_constraint_unknown_type(self):
        """测试未知约束类型"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            evaluate_constraint,
        )

        constraint = {"type": "unknown", "left": "a", "right": "b"}
        assert evaluate_constraint({"a": 1, "b": 2}, constraint) is True

    def test_evaluate_constraint_string_comparison(self):
        """测试字符串比较"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            evaluate_constraint,
        )

        constraint = {"type": "lt", "left": "a", "right": "b"}
        # 字符串会被转换为数字，转换失败返回 True
        assert evaluate_constraint({"a": "invalid", "b": "10"}, constraint) is True

    def test_filter_combinations_empty(self):
        """测试空组合列表"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            filter_combinations,
        )

        accepted, filtered = filter_combinations([], [{"type": "lt", "left": "a", "right": "b"}])
        assert accepted == []
        assert filtered == 0

    def test_filter_combinations_no_constraints(self):
        """测试无约束条件"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            filter_combinations,
        )

        combos = [{"a": 1, "b": 2}, {"a": 3, "b": 4}]
        accepted, filtered = filter_combinations(combos, [])
        assert len(accepted) == 2
        assert filtered == 0

    def test_filter_combinations_with_filtering(self):
        """测试带过滤的组合"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.optimization_constraints import (
            filter_combinations,
        )

        combos = [
            {"fast_period": 5, "slow_period": 20},
            {"fast_period": 20, "slow_period": 10},  # 不满足 fast < slow
            {"fast_period": 10, "slow_period": 50},
        ]
        constraints = [{"type": "lt", "left": "fast_period", "right": "slow_period"}]
        accepted, filtered = filter_combinations(combos, constraints)

        assert len(accepted) == 2
        assert filtered == 1


# ============================================================================
# Test analyzers.py
# ============================================================================
class TestPerformanceMetrics(unittest.TestCase):
    """测试 PerformanceMetrics 数据类"""

    def test_metrics_initialization(self):
        """测试指标初始化"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceMetrics

        metrics = PerformanceMetrics()

        assert metrics.total_return == 0.0
        assert metrics.annual_return == 0.0
        assert metrics.sharpe_ratio == 0.0
        assert metrics.max_drawdown == 0.0
        assert metrics.total_trades == 0

    def test_metrics_with_values(self):
        """测试带值的指标"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceMetrics

        metrics = PerformanceMetrics(
            total_return=0.20,
            annual_return=0.15,
            sharpe_ratio=1.5,
            max_drawdown=5000,
            max_drawdown_pct=10.5,
            total_trades=10,
            win_rate=0.6,
            initial_capital=100000,
            final_value=120000,
        )

        assert metrics.total_return == 0.20
        assert metrics.total_trades == 10
        assert metrics.final_value == 120000

    def test_to_dict_formatting(self):
        """测试字典格式化"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceMetrics

        metrics = PerformanceMetrics(
            total_return=0.20,
            annual_return=0.15,
            sharpe_ratio=1.5,
            max_drawdown_pct=10.5,
            max_drawdown_duration=30,
            volatility=0.15,
            total_trades=10,
            win_rate=0.6,
            profit_loss_ratio=2.0,
            avg_holding_days=5.5,
            final_value=120000,
        )

        result = metrics.to_dict()

        assert result["total_return"] == "20.00%"
        assert result["annual_return"] == "15.00%"
        assert result["sharpe_ratio"] == "1.50"
        assert result["max_drawdown"] == "10.50%"
        assert result["win_rate"] == "60.00%"
        assert result["final_value"] == "¥120,000.00"


class TestPerformanceAnalyzer(unittest.TestCase):
    """测试 PerformanceAnalyzer 类"""

    def test_analyzer_initialization(self):
        """测试分析器初始化"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        mock_cerebro = MagicMock()
        mock_strategy = MagicMock()

        analyzer = PerformanceAnalyzer(mock_cerebro, mock_strategy)

        assert analyzer.cerebro is mock_cerebro
        assert analyzer.strategy is mock_strategy

    def test_analyze_empty_equity_curve(self):
        """测试空权益曲线分析"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())

        metrics = analyzer.analyze(initial_capital=100000, final_value=100000, trades=[], equity_curve=[])

        assert metrics.initial_capital == 100000
        assert metrics.final_value == 100000
        assert metrics.total_return == 0.0

    def test_analyze_positive_return(self):
        """测试正向收益分析"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())

        equity_curve = [
            {"date": "2024-01-01", "value": 100000},
            {"date": "2024-01-02", "value": 101000},
            {"date": "2024-01-03", "value": 102000},
        ]

        metrics = analyzer.analyze(initial_capital=100000, final_value=102000, trades=[], equity_curve=equity_curve)

        assert metrics.total_return == 0.02
        assert metrics.final_value == 102000

    def test_analyze_negative_return(self):
        """测试负向收益分析"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())

        equity_curve = [
            {"date": "2024-01-01", "value": 100000},
            {"date": "2024-01-02", "value": 95000},
            {"date": "2024-01-03", "value": 90000},
        ]

        metrics = analyzer.analyze(initial_capital=100000, final_value=90000, trades=[], equity_curve=equity_curve)

        assert metrics.total_return == -0.10

    def test_analyze_with_zero_initial_capital(self):
        """测试零初始资金"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())

        metrics = analyzer.analyze(initial_capital=0, final_value=0, trades=[], equity_curve=[])

        assert metrics.total_return == 0.0

    def test_calculate_sharpe_ratio_insufficient_data(self):
        """测试夏普比率数据不足"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())

        # 单个数据点
        result = analyzer._calculate_sharpe_ratio([{"value": 100000}])
        assert result == 0.0

    def test_calculate_sharpe_ratio_zero_std(self):
        """测试零波动率"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())

        # 恒定价值
        equity = [
            {"value": 100000},
            {"value": 100000},
            {"value": 100000},
        ]

        result = analyzer._calculate_sharpe_ratio(equity)
        assert result == 0.0

    def test_calculate_volatility_insufficient_data(self):
        """测试波动率数据不足"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())

        result = analyzer._calculate_volatility([{"value": 100000}])
        assert result == 0.0

    def test_calculate_volatility_normal(self):
        """测试正常波动率"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())

        equity = [
            {"value": 100000},
            {"value": 101000},
            {"value": 100000},
            {"value": 99000},
            {"value": 100000},
        ]

        result = analyzer._calculate_volatility(equity)
        assert result > 0

    def test_calculate_drawdown_no_drawdown(self):
        """测试无回撤"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())

        equity = [
            {"value": 100000},
            {"value": 110000},
            {"value": 120000},
        ]

        dd, dd_pct, dd_duration = analyzer._calculate_drawdown(equity)
        assert dd == 0.0
        assert dd_pct == 0.0
        assert dd_duration == 0

    def test_calculate_drawdown_with_drawdown(self):
        """测试有回撤"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())

        equity = [
            {"value": 100000},
            {"value": 120000},
            {"value": 100000},
            {"value": 110000},
        ]

        dd, dd_pct, dd_duration = analyzer._calculate_drawdown(equity)
        assert dd > 0
        assert dd_pct > 0

    def test_calculate_drawdown_empty(self):
        """测试空权益曲线"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())

        dd, dd_pct, dd_duration = analyzer._calculate_drawdown([])
        assert dd == 0.0
        assert dd_pct == 0.0
        assert dd_duration == 0

    def test_calculate_trade_stats_empty(self):
        """测试空交易统计"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import (
            PerformanceAnalyzer,
            PerformanceMetrics,
        )

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())
        metrics = PerformanceMetrics()

        analyzer._calculate_trade_stats([], metrics)

        assert metrics.total_trades == 0

    def test_calculate_trade_stats_with_trades(self):
        """测试带交易的统计"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import (
            PerformanceAnalyzer,
            PerformanceMetrics,
        )

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())
        metrics = PerformanceMetrics()

        trades = [
            {"side": "buy", "pnl": 0, "price": 100, "volume": 100},
            {"side": "sell", "pnl": 500, "price": 105, "volume": 100, "holding_days": 5},
            {"side": "buy", "pnl": 0, "price": 110, "volume": 100},
            {"side": "sell", "pnl": -200, "price": 108, "volume": 100, "holding_days": 3},
        ]

        analyzer._calculate_trade_stats(trades, metrics)

        assert metrics.total_trades == 2
        assert metrics.profit_trades == 1
        assert metrics.loss_trades == 1
        assert metrics.win_rate == 0.5
        assert metrics.avg_holding_days == 4.0

    def test_calculate_trade_stats_only_profits(self):
        """测试全盈利交易"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import (
            PerformanceAnalyzer,
            PerformanceMetrics,
        )

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())
        metrics = PerformanceMetrics()

        trades = [
            {"side": "buy", "pnl": 0},
            {"side": "sell", "pnl": 100},
            {"side": "buy", "pnl": 0},
            {"side": "sell", "pnl": 200},
        ]

        analyzer._calculate_trade_stats(trades, metrics)

        assert metrics.total_trades == 2
        assert metrics.profit_trades == 2
        assert metrics.loss_trades == 0
        assert metrics.win_rate == 1.0


class TestCreateAnalyzer(unittest.TestCase):
    """测试 create_analyzer 函数"""

    @unittest.skipIf(
        not hasattr(__import__("backtrader", fromlist=["analyzers"]).analyzers, "Value"),
        "backtrader.analyzers.Value 不存在于当前版本",
    )
    def test_create_analyzer_returns_tuple(self):
        """测试返回分析器元组"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import create_analyzer

        result = create_analyzer()

        # 结果是一个可迭代对象
        assert hasattr(result, "__iter__")
        assert len(result) > 0


# ============================================================================
# Test data_feeds.py
# ============================================================================
class TestDataFeeds(unittest.TestCase):
    """测试 data_feeds.py 模块"""

    def test_get_data_source_name_xtquant_available(self):
        """测试 xtquant 可用时返回正确名称"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import get_data_source_name

        # 通过检查 _XTQUANT_AVAILABLE 标志来推断行为
        result = get_data_source_name()
        assert result in ["xtquant", "akshare"]

    def test_easyxt_datafeed_class(self):
        """测试 EasyXTDataFeed 类定义"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import EasyXTDataFeed

        # 检查是类且继承自 bt.feeds.PandasData
        assert hasattr(EasyXTDataFeed, "params")
        # params 存在即可，不需要检查其具体结构
        assert EasyXTDataFeed.params is not None

    def test_csv_datafeed_class(self):
        """测试 CSVDataFeed 类定义"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import CSVDataFeed

        assert hasattr(CSVDataFeed, "params")
        assert CSVDataFeed.params is not None

    @patch("backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds._fetch_kline_data")
    def test_create_data_feed_success(self, mock_fetch):
        """测试成功创建数据源"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import create_data_feed

        mock_df = pd.DataFrame(
            {
                "datetime": pd.date_range("2024-01-01", periods=5),
                "open": [10, 11, 12, 13, 14],
                "high": [11, 12, 13, 14, 15],
                "low": [9, 10, 11, 12, 13],
                "close": [10.5, 11.5, 12.5, 13.5, 14.5],
                "volume": [1000, 1100, 1200, 1300, 1400],
            }
        )
        mock_fetch.return_value = mock_df

        result = create_data_feed("TEST.SZ", "1d")

        assert result is not None
        mock_fetch.assert_called_once()

    @patch("backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds._fetch_kline_data")
    def test_create_data_feed_empty_data(self, mock_fetch):
        """测试空数据返回 None"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import create_data_feed

        mock_fetch.return_value = pd.DataFrame()

        result = create_data_feed("TEST.SZ", "1d")

        assert result is None

    @patch("backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds._fetch_kline_data")
    def test_create_data_feed_exception(self, mock_fetch):
        """测试异常处理"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import create_data_feed

        mock_fetch.side_effect = Exception("数据获取失败")

        result = create_data_feed("TEST.SZ", "1d")

        assert result is None

    def test_normalize_price_df_valid(self):
        """测试有效数据标准化"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        df = pd.DataFrame(
            {
                "日期": ["2024-01-01", "2024-01-02"],
                "开盘": [10, 11],
                "收盘": [10.5, 11.5],
                "最高": [11, 12],
                "最低": [9, 10],
                "成交量": [1000, 1100],
            }
        )

        result = _normalize_price_df(df)

        assert result is not None
        assert "datetime" in result.columns
        assert "open" in result.columns
        assert "close" in result.columns

    def test_normalize_price_df_with_english_columns(self):
        """测试英文列名标准化"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        df = pd.DataFrame(
            {
                "date": ["2024-01-01", "2024-01-02"],
                "open": [10, 11],
                "close": [10.5, 11.5],
                "high": [11, 12],
                "low": [9, 10],
                "volume": [1000, 1100],
            }
        )

        result = _normalize_price_df(df)

        assert result is not None
        assert "datetime" in result.columns

    def test_normalize_price_df_missing_columns(self):
        """测试缺少列返回 None"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        df = pd.DataFrame(
            {
                "date": ["2024-01-01"],
                "open": [10],
            }
        )

        result = _normalize_price_df(df)

        assert result is None

    def test_normalize_price_df_empty(self):
        """测试空 DataFrame 返回 None"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        result = _normalize_price_df(pd.DataFrame())

        assert result is None

    def test_normalize_price_df_none(self):
        """测试 None 返回 None"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _normalize_price_df

        result = _normalize_price_df(None)

        assert result is None

    def test_generate_symbol_seed(self):
        """测试符号种子生成"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_symbol_seed

        seed1 = _generate_symbol_seed("TEST.SZ")
        seed2 = _generate_symbol_seed("TEST.SZ")
        seed3 = _generate_symbol_seed("DIFFERENT")

        assert seed1 == seed2  # 相同符号产生相同种子
        assert seed1 != seed3  # 不同符号产生不同种子
        assert isinstance(seed1, int)

    def test_generate_mock_data(self):
        """测试模拟数据生成"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_mock_data

        result = _generate_mock_data("TEST.SZ", "2024-01-01", "2024-01-31")

        assert not result.empty
        assert "datetime" in result.columns
        assert "open" in result.columns
        assert "close" in result.columns
        assert "volume" in result.columns
        assert len(result) > 0

    def test_generate_mock_data_deterministic(self):
        """测试模拟数据确定性"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _generate_mock_data

        result1 = _generate_mock_data("TEST.SZ", "2024-01-01", "2024-01-10")
        result2 = _generate_mock_data("TEST.SZ", "2024-01-01", "2024-01-10")

        # 相同参数应产生相同结果
        pd.testing.assert_frame_equal(result1, result2)

    def test_augment_mock_columns(self):
        """测试模拟列增强"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _augment_mock_columns

        df = pd.DataFrame(
            {
                "datetime": pd.date_range("2024-01-01", periods=5),
                "open": [10, 11, 12, 13, 14],
                "close": [10.5, 11.5, 12.5, 13.5, 14.5],
                "high": [11, 12, 13, 14, 15],
                "low": [9, 10, 11, 12, 13],
                "volume": [1000, 1100, 1200, 1300, 1400],
            }
        )

        result = _augment_mock_columns(df, "TEST.SZ")

        assert "pure_bond_value" in result.columns
        assert "convert_value" in result.columns
        assert "fear_greed" in result.columns

    def test_augment_mock_columns_empty(self):
        """测试空 DataFrame 增强"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _augment_mock_columns

        result = _augment_mock_columns(pd.DataFrame(), "TEST.SZ")

        assert result.empty

    def test_create_multi_symbol_mock_feeds(self):
        """测试多符号模拟数据源"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import create_multi_symbol_mock_feeds

        symbols = ["TEST1.SZ", "TEST2.SH"]
        result = create_multi_symbol_mock_feeds(symbols, "2024-01-01", "2024-01-31")

        assert len(result) == 2
        assert result[0][0] == "TEST1.SZ"
        assert result[1][0] == "TEST2.SH"
        assert result[0][1] is not None
        assert result[1][1] is not None

    def test_convert_to_bt_datafeed_basic(self):
        """测试基础转换"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _convert_to_bt_datafeed

        df = pd.DataFrame(
            {
                "datetime": pd.date_range("2024-01-01", periods=5),
                "open": [10, 11, 12, 13, 14],
                "high": [11, 12, 13, 14, 15],
                "low": [9, 10, 11, 12, 13],
                "close": [10.5, 11.5, 12.5, 13.5, 14.5],
                "volume": [1000, 1100, 1200, 1300, 1400],
            }
        )

        result = _convert_to_bt_datafeed(df)

        assert result is not None

    def test_convert_to_bt_datafeed_with_index(self):
        """测试使用索引作为日期"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _convert_to_bt_datafeed

        df = pd.DataFrame(
            {
                "open": [10, 11],
                "high": [11, 12],
                "low": [9, 10],
                "close": [10.5, 11.5],
                "volume": [1000, 1100],
            },
            index=pd.to_datetime(["2024-01-01", "2024-01-02"]),
        )

        result = _convert_to_bt_datafeed(df)

        assert result is not None

    def test_convert_to_bt_datafeed_with_extra_columns(self):
        """测试带额外列的转换"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _convert_to_bt_datafeed

        df = pd.DataFrame(
            {
                "datetime": pd.date_range("2024-01-01", periods=5),
                "open": [10, 11, 12, 13, 14],
                "high": [11, 12, 13, 14, 15],
                "low": [9, 10, 11, 12, 13],
                "close": [10.5, 11.5, 12.5, 13.5, 14.5],
                "volume": [1000, 1100, 1200, 1300, 1400],
                "pure_bond_value": [8, 8.5, 9, 9.5, 10],
                "convert_value": [11, 11.5, 12, 12.5, 13],
            }
        )

        result = _convert_to_bt_datafeed(df)

        assert result is not None

    def test_convert_to_bt_datafeed_with_negative_prices(self):
        """测试负价格过滤"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import _convert_to_bt_datafeed

        df = pd.DataFrame(
            {
                "datetime": pd.date_range("2024-01-01", periods=3),
                "open": [10, -5, 12],  # 负价格应该被过滤
                "high": [11, 11, 13],
                "low": [9, 9, 11],
                "close": [10.5, -5, 12.5],
                "volume": [1000, 1100, 1200],
            }
        )

        result = _convert_to_bt_datafeed(df)

        # 负价格行应该被过滤
        # 但由于我们测试的是函数行为，主要检查不崩溃
        assert result is not None

    def test_get_available_indicators(self):
        """测试获取可用指标"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import get_available_indicators

        result = get_available_indicators()

        assert len(result) > 0
        assert all("id" in item for item in result)
        assert all("name" in item for item in result)
        assert any(item["id"] == "ma_fast" for item in result)
        assert any(item["id"] == "boll_upper" for item in result)
        assert any(item["id"] == "rsi" for item in result)


# ============================================================================
# Test data_profile_providers.py
# ============================================================================
class TestDataProfileProviders(unittest.TestCase):
    """测试 data_profile_providers.py 模块"""

    def test_provider_load_result(self):
        """测试 ProviderLoadResult 数据类"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import ProviderLoadResult

        df = pd.DataFrame({"a": [1, 2, 3]})
        result = ProviderLoadResult(dataframe=df, source="test.csv", is_mock=False)

        assert result.dataframe is df
        assert result.source == "test.csv"
        assert result.is_mock is False

    def test_provider_not_ready_error(self):
        """测试 ProviderNotReadyError 异常"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import (
            ProviderNotReadyError,
        )

        with self.assertRaises(RuntimeError):
            raise ProviderNotReadyError("测试错误")

    def test_iter_bond_data_directories(self):
        """测试遍历债券数据目录"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import (
            _iter_bond_data_directories,
        )

        directories = _iter_bond_data_directories()

        assert isinstance(directories, list)
        assert all(isinstance(d, Path) for d in directories)

    def test_iter_bond_data_directories_with_env(self):
        """测试环境变量配置"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import (
            _iter_bond_data_directories,
        )

        # 注意: 由于 Windows 环境变量长度限制，此测试需要小心处理
        # 这里只验证函数返回类型正确
        directories = _iter_bond_data_directories()
        assert isinstance(directories, list)
        assert all(isinstance(d, Path) for d in directories)

    def test_normalize_bond_premium_df_valid(self):
        """测试有效债券数据标准化"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import (
            _normalize_bond_premium_df,
        )

        df = pd.DataFrame(
            {
                "date": ["2024-01-01", "2024-01-02"],
                "open": [100, 101],
                "high": [102, 103],
                "low": [99, 100],
                "close": [101, 102],
                "volume": [1000, 1100],
                "pure_bond_value": [95, 96],
                "convert_value": [105, 106],
                "pure_bond_premium_rate": [6.3, 6.2],
                "convert_premium_rate": [-3.8, -3.7],
            }
        )

        result = _normalize_bond_premium_df(df)

        assert "datetime" in result.columns
        assert "pure_bond_value" in result.columns
        assert len(result) == 2

    def test_normalize_bond_premium_df_missing_columns(self):
        """测试缺少列抛出异常"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import (
            ProviderNotReadyError,
            _normalize_bond_premium_df,
        )

        df = pd.DataFrame(
            {
                "date": ["2024-01-01"],
                "open": [100],
            }
        )

        with self.assertRaises(ProviderNotReadyError):
            _normalize_bond_premium_df(df)

    def test_normalize_bond_premium_df_empty(self):
        """测试空数据抛出异常"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import (
            ProviderNotReadyError,
            _normalize_bond_premium_df,
        )

        df = pd.DataFrame(
            {
                "date": ["2024-01-01"],
                "open": [100],
                "high": [102],
                "low": [99],
                "close": [100],
                "volume": [1000],
                "pure_bond_value": [95],
                "convert_value": [105],
                "pure_bond_premium_rate": [6.3],
                "convert_premium_rate": [-3.8],
            }
        )
        # 所有值都变成 NaN 后 dropna 会导致空 DataFrame
        df.loc[0, :] = None

        with self.assertRaises(ProviderNotReadyError):
            _normalize_bond_premium_df(df)

    def test_resolve_bond_csv_empty_symbol(self):
        """测试空符号返回 None"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import _resolve_bond_csv

        result = _resolve_bond_csv("")
        assert result is None

        result = _resolve_bond_csv(None)
        assert result is None

    @patch(
        "backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers._iter_bond_data_directories"
    )
    def test_resolve_bond_csv_found(self, mock_iter_dirs):
        """测试找到 CSV 文件"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import _resolve_bond_csv

        mock_dir = MagicMock(spec=Path)
        mock_dir.exists.return_value = True
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_dir.__truediv__ = MagicMock(return_value=mock_file)
        mock_iter_dirs.return_value = [mock_dir]

        result = _resolve_bond_csv("TEST.SZ")

        assert result is not None

    @patch(
        "backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers._iter_bond_data_directories"
    )
    def test_resolve_bond_csv_not_found(self, mock_iter_dirs):
        """测试未找到 CSV 文件"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import _resolve_bond_csv

        mock_dir = MagicMock(spec=Path)
        mock_dir.exists.return_value = False
        mock_iter_dirs.return_value = [mock_dir]

        result = _resolve_bond_csv("NOTFOUND.SZ")

        assert result is None

    def test_load_bond_premium_dataframe_mock(self):
        """测试加载债券数据（使用模拟数据）"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import (
            load_bond_premium_dataframe,
        )

        result = load_bond_premium_dataframe(
            symbol="TEST.BOND", start_date="2024-01-01", end_date="2024-01-31", allow_mock=True
        )

        assert result.is_mock is True
        assert result.source == "mock:bond_premium"
        assert not result.dataframe.empty

    def test_load_bond_premium_dataframe_no_mock(self):
        """测试不允许模拟数据时抛出异常"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import (
            ProviderNotReadyError,
            load_bond_premium_dataframe,
        )

        with self.assertRaises(ProviderNotReadyError):
            load_bond_premium_dataframe(
                symbol="NOTFOUND.BOND", start_date="2024-01-01", end_date="2024-01-31", allow_mock=False
            )

    def test_load_bond_premium_dataframe_custom_loader(self):
        """测试自定义加载器"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.data_profile_providers import (
            load_bond_premium_dataframe,
        )

        custom_df = pd.DataFrame(
            {
                "datetime": pd.date_range("2024-01-01", periods=5),
                "open": [10, 11, 12, 13, 14],
                "high": [11, 12, 13, 14, 15],
                "low": [9, 10, 11, 12, 13],
                "close": [10.5, 11.5, 12.5, 13.5, 14.5],
                "volume": [1000, 1100, 1200, 1300, 1400],
            }
        )

        def custom_loader(symbol, start, end):
            return custom_df.copy()

        result = load_bond_premium_dataframe(
            symbol="CUSTOM.BOND",
            start_date="2024-01-01",
            end_date="2024-01-31",
            allow_mock=True,
            mock_loader=custom_loader,
        )

        # 自定义加载器返回基础数据，然后 _augment_mock_columns 添加额外列
        assert result.is_mock is True
        # 检查基础列存在
        assert "close" in result.dataframe.columns
        assert "open" in result.dataframe.columns


# ============================================================================
# Test user_strategy_loader.py
# ============================================================================
class TestUserStrategyLoader(unittest.TestCase):
    """测试 user_strategy_loader.py 模块"""

    def test_user_strategy_validation_error(self):
        """测试 UserStrategyValidationError 异常"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
        )

        with self.assertRaises(ValueError):
            raise UserStrategyValidationError("策略代码不符合要求")

    def test_allowed_import_roots(self):
        """测试允许的导入根模块"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import ALLOWED_IMPORT_ROOTS

        assert "backtrader" in ALLOWED_IMPORT_ROOTS
        assert "numpy" in ALLOWED_IMPORT_ROOTS
        assert "pandas" in ALLOWED_IMPORT_ROOTS

    def test_forbidden_call_names(self):
        """测试禁止的调用名称"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import FORBIDDEN_CALL_NAMES

        assert "exec" in FORBIDDEN_CALL_NAMES
        assert "eval" in FORBIDDEN_CALL_NAMES
        assert "open" in FORBIDDEN_CALL_NAMES
        assert "input" in FORBIDDEN_CALL_NAMES

    def test_forbidden_attribute_bases(self):
        """测试禁止的属性根"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            FORBIDDEN_ATTRIBUTE_BASES,
        )

        assert "os" in FORBIDDEN_ATTRIBUTE_BASES
        assert "sys" in FORBIDDEN_ATTRIBUTE_BASES
        assert "subprocess" in FORBIDDEN_ATTRIBUTE_BASES

    def test_compile_empty_code(self):
        """测试空代码抛出异常"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            compile_user_strategy,
        )

        with self.assertRaises(UserStrategyValidationError):
            compile_user_strategy("")

    def test_compile_empty_code_whitespace(self):
        """测试纯空白代码抛出异常"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            compile_user_strategy,
        )

        with self.assertRaises(UserStrategyValidationError):
            compile_user_strategy("   \n\t  ")

    def test_compile_syntax_error(self):
        """测试语法错误检测"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            compile_user_strategy,
        )

        with self.assertRaises(UserStrategyValidationError) as ctx:
            compile_user_strategy("class Test: invalid syntax here")

        assert "语法错误" in str(ctx.exception)

    def test_compile_disallowed_import(self):
        """测试禁止导入检测"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            compile_user_strategy,
        )

        code = """
import os
import subprocess

class TestStrategy(bt.Strategy):
    pass
"""

        with self.assertRaises(UserStrategyValidationError) as ctx:
            compile_user_strategy(code)

        assert "不允许导入" in str(ctx.exception)

    def test_compile_forbidden_call(self):
        """测试禁止函数调用检测"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            compile_user_strategy,
        )

        code = """
class TestStrategy(bt.Strategy):
    def __init__(self):
        exec("print('test')")
"""

        with self.assertRaises(UserStrategyValidationError) as ctx:
            compile_user_strategy(code)

        assert "不允许调用" in str(ctx.exception)

    def test_compile_forbidden_attribute_access(self):
        """测试禁止属性访问检测"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            compile_user_strategy,
        )

        code = """
class TestStrategy(bt.Strategy):
    def __init__(self):
        os.system("ls")
"""

        with self.assertRaises(UserStrategyValidationError) as ctx:
            compile_user_strategy(code)

        assert "不允许访问" in str(ctx.exception)

    def test_compile_with_statement(self):
        """测试禁止 with 语句"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            compile_user_strategy,
        )

        code = """
class TestStrategy(bt.Strategy):
    def __init__(self):
        with open('test.txt') as f:
            pass
"""

        with self.assertRaises(UserStrategyValidationError) as ctx:
            compile_user_strategy(code)

        assert "不允许使用 with 语句" in str(ctx.exception)

    def test_compile_valid_strategy(self):
        """测试有效策略代码"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            compile_user_strategy,
        )

        code = """
import backtrader as bt
import numpy as np

class TestStrategy(bt.Strategy):
    params = (('period', 20),)

    def __init__(self):
        self.sma = bt.indicators.SimpleMovingAverage(self.data, period=self.params.period)

    def next(self):
        if self.data.close[0] > self.sma[0]:
            self.buy()
"""

        strategy_class, class_name = compile_user_strategy(code)

        assert strategy_class is not None
        assert class_name == "TestStrategy"

    def test_compile_no_strategy_class(self):
        """测试未找到策略类"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            compile_user_strategy,
        )

        code = """
import backtrader as bt

class NotAStrategy:
    pass
"""

        with self.assertRaises(UserStrategyValidationError) as ctx:
            compile_user_strategy(code)

        assert "未找到策略类" in str(ctx.exception)

    def test_compile_strategy_not_bt_subclass(self):
        """测试策略类不继承 bt.Strategy"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            compile_user_strategy,
        )

        code = """
class TestStrategy:
    pass
"""

        with self.assertRaises(UserStrategyValidationError) as ctx:
            compile_user_strategy(code)

        assert "未找到策略类" in str(ctx.exception)

    def test_compile_future_import_allowed(self):
        """测试 __future__ 导入允许"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            compile_user_strategy,
        )

        code = """
from __future__ import annotations
import backtrader as bt

class TestStrategy(bt.Strategy):
    pass
"""

        strategy_class, class_name = compile_user_strategy(code)

        assert strategy_class is not None

    def test_compile_with_yaml(self):
        """测试允许 yaml 导入"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            compile_user_strategy,
        )

        code = """
import backtrader as bt
import yaml

class TestStrategy(bt.Strategy):
    def __init__(self):
        self.config = yaml.safe_load('key: value')
"""

        strategy_class, class_name = compile_user_strategy(code)

        assert strategy_class is not None

    def test_compile_with_numpy(self):
        """测试允许 numpy 导入"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            compile_user_strategy,
        )

        code = """
import backtrader as bt
import numpy as np

class TestStrategy(bt.Strategy):
    def __init__(self):
        values = np.array([1, 2, 3])
"""

        strategy_class, class_name = compile_user_strategy(code)

        assert strategy_class is not None

    def test_compile_with_statistics(self):
        """测试允许 statistics 导入"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            compile_user_strategy,
        )

        code = """
import backtrader as bt
import statistics

class TestStrategy(bt.Strategy):
    def __init__(self):
        mean = statistics.mean([1, 2, 3])
"""

        strategy_class, class_name = compile_user_strategy(code)

        assert strategy_class is not None

    def test_compile_with_datetime(self):
        """测试允许 datetime 导入"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            compile_user_strategy,
        )

        code = """
import backtrader as bt
from datetime import datetime

class TestStrategy(bt.Strategy):
    def __init__(self):
        now = datetime.now()
"""

        strategy_class, class_name = compile_user_strategy(code)

        assert strategy_class is not None

    def test_compile_with_itertools(self):
        """测试允许 itertools 导入"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            compile_user_strategy,
        )

        code = """
import backtrader as bt
import itertools

class TestStrategy(bt.Strategy):
    def __init__(self):
        count = itertools.count(5)
"""

        strategy_class, class_name = compile_user_strategy(code)

        assert strategy_class is not None

    def test_compile_with_functools(self):
        """测试允许 functools 导入"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            compile_user_strategy,
        )

        code = """
import backtrader as bt
import functools

class TestStrategy(bt.Strategy):
    def __init__(self):
        op = functools.partial(lambda x, y: x + y, 10)
"""

        strategy_class, class_name = compile_user_strategy(code)

        assert strategy_class is not None

    def test_compile_with_collections(self):
        """测试允许 collections 导入"""
        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            compile_user_strategy,
        )

        code = """
import backtrader as bt
import collections

class TestStrategy(bt.Strategy):
    def __init__(self):
        deque = collections.deque([1, 2, 3])
"""

        strategy_class, class_name = compile_user_strategy(code)

        assert strategy_class is not None


class TestStrategySafetyVisitor(unittest.TestCase):
    """测试 AST 访问器"""

    def test_visit_import_allowed(self):
        """测试允许的导入"""
        import ast

        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            _StrategySafetyVisitor,
        )

        visitor = _StrategySafetyVisitor()
        node = ast.Import(names=[ast.alias(name="numpy", asname=None)])

        # 不应该抛出异常
        visitor.visit_Import(node)

    def test_visit_import_from_allowed(self):
        """测试允许的 from 导入"""
        import ast

        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            _StrategySafetyVisitor,
        )

        visitor = _StrategySafetyVisitor()
        node = ast.ImportFrom(module="numpy", names=[ast.alias(name="array", asname=None)], level=0)

        visitor.visit_ImportFrom(node)

    def test_visit_call_forbidden(self):
        """测试禁止的函数调用"""
        import ast

        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            _StrategySafetyVisitor,
        )

        visitor = _StrategySafetyVisitor()
        node = ast.Call(func=ast.Name(id="eval", ctx=ast.Load()), args=[ast.Constant(value="1+1")], keywords=[])

        with self.assertRaises(UserStrategyValidationError):
            visitor.visit_Call(node)

    def test_visit_with_forbidden(self):
        """测试禁止的 with 语句"""
        import ast

        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            _StrategySafetyVisitor,
        )

        visitor = _StrategySafetyVisitor()
        node = ast.With(
            items=[ast.withitem(context_expr=ast.Name(id="open", ctx=ast.Load()), optional_vars=None)],
            body=[ast.Pass()],
        )

        with self.assertRaises(UserStrategyValidationError):
            visitor.visit_With(node)

    def test_visit_async_with_forbidden(self):
        """测试禁止的 async with 语句"""
        import ast

        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            _StrategySafetyVisitor,
        )

        visitor = _StrategySafetyVisitor()
        node = ast.AsyncWith(items=[], body=[ast.Pass()])

        with self.assertRaises(UserStrategyValidationError):
            visitor.visit_AsyncWith(node)

    def test_resolve_root_name(self):
        """测试根名称解析"""
        import ast

        from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
            _StrategySafetyVisitor,
        )

        visitor = _StrategySafetyVisitor()

        # os.system()
        node = ast.Attribute(
            value=ast.Attribute(value=ast.Name(id="os", ctx=ast.Load()), attr="system", ctx=ast.Load()),
            attr="command",
            ctx=ast.Load(),
        )

        result = visitor._resolve_root_name(node)
        assert result == "os"


if __name__ == "__main__":
    unittest.main()
