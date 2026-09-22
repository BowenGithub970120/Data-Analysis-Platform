"""
单元测试: backend/src/apps/backtest/infrastructure/backtrader_engine/analyzers.py

覆盖要点：
- PerformanceMetrics 数据类
- PerformanceAnalyzer.analyze
- _calculate_sharpe_ratio
- _calculate_volatility
- _calculate_drawdown
- _calculate_trade_stats
- create_analyzer
"""

from unittest.mock import MagicMock

import numpy as np

# ── PerformanceMetrics 测试 ─────────────────────────────────────────────────


class TestPerformanceMetrics:
    def test_default_values(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceMetrics

        m = PerformanceMetrics()
        assert m.total_return == 0.0
        assert m.annual_return == 0.0
        assert m.sharpe_ratio == 0.0
        assert m.max_drawdown == 0.0
        assert m.total_trades == 0
        assert m.win_rate == 0.0

    def test_to_dict(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceMetrics

        m = PerformanceMetrics(
            total_return=0.15,
            annual_return=0.12,
            sharpe_ratio=1.5,
            max_drawdown_pct=0.10,
            max_drawdown_duration=30,
            volatility=0.20,
            total_trades=10,
            profit_trades=6,
            loss_trades=4,
            win_rate=0.6,
            avg_profit=500.0,
            avg_loss=300.0,
            profit_loss_ratio=1.67,
            avg_holding_days=5.5,
            final_value=115000.0,
        )
        d = m.to_dict()
        assert "total_return" in d
        assert d["total_return"] == "15.00%"
        assert d["sharpe_ratio"] == "1.50"
        assert d["max_drawdown_duration"] == 30


# ── _calculate_sharpe_ratio 测试 ───────────────────────────────────────────


class TestCalculateSharpeRatio:
    def _make_analyzer(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        cerebro = MagicMock()
        strategy = MagicMock()
        return PerformanceAnalyzer(cerebro, strategy)

    def test_empty_equity_curve(self):
        analyzer = self._make_analyzer()
        assert analyzer._calculate_sharpe_ratio([]) == 0.0

    def test_single_point(self):
        analyzer = self._make_analyzer()
        assert analyzer._calculate_sharpe_ratio([{"value": 100}]) == 0.0

    def test_positive_returns(self):
        analyzer = self._make_analyzer()
        equity = [{"value": 100 + i * 10} for i in range(30)]
        result = analyzer._calculate_sharpe_ratio(equity)
        assert isinstance(result, float)
        assert result > 0

    def test_flat_returns(self):
        analyzer = self._make_analyzer()
        equity = [{"value": 100.0} for _ in range(10)]
        result = analyzer._calculate_sharpe_ratio(equity)
        assert result == 0.0

    def test_zero_prev_value(self):
        analyzer = self._make_analyzer()
        equity = [{"value": 0}, {"value": 100}]
        result = analyzer._calculate_sharpe_ratio(equity)
        assert isinstance(result, float)

    def test_negative_returns(self):
        analyzer = self._make_analyzer()
        equity = [{"value": 100 - i * 2} for i in range(10)]
        result = analyzer._calculate_sharpe_ratio(equity)
        assert isinstance(result, float)


# ── _calculate_volatility 测试 ─────────────────────────────────────────────


class TestCalculateVolatility:
    def _make_analyzer(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        return PerformanceAnalyzer(MagicMock(), MagicMock())

    def test_empty_equity(self):
        assert self._make_analyzer()._calculate_volatility([]) == 0.0

    def test_single_point(self):
        assert self._make_analyzer()._calculate_volatility([{"value": 100}]) == 0.0

    def test_volatile_equity(self):
        analyzer = self._make_analyzer()
        equity = [{"value": 100 + np.random.randn() * 20} for _ in range(30)]
        result = analyzer._calculate_volatility(equity)
        assert result > 0

    def test_stable_equity(self):
        analyzer = self._make_analyzer()
        equity = [{"value": 100.0 + i * 0.1} for i in range(30)]
        result = analyzer._calculate_volatility(equity)
        assert result >= 0


# ── _calculate_drawdown 测试 ───────────────────────────────────────────────


class TestCalculateDrawdown:
    def _make_analyzer(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        return PerformanceAnalyzer(MagicMock(), MagicMock())

    def test_empty_curve(self):
        dd, dd_pct, duration = self._make_analyzer()._calculate_drawdown([])
        assert dd == 0.0
        assert dd_pct == 0.0
        assert duration == 0

    def test_monotonically_increasing(self):
        analyzer = self._make_analyzer()
        equity = [{"value": 100 + i} for i in range(10)]
        dd, dd_pct, duration = analyzer._calculate_drawdown(equity)
        assert dd == 0.0
        assert dd_pct == 0.0
        assert duration == 0

    def test_drawdown_then_recovery(self):
        analyzer = self._make_analyzer()
        equity = [
            {"value": 100},
            {"value": 110},
            {"value": 90},  # drawdown from 110
            {"value": 80},  # deeper drawdown
            {"value": 120},  # recovery
        ]
        dd, dd_pct, duration = analyzer._calculate_drawdown(equity)
        assert dd > 0
        assert dd_pct > 0
        assert duration > 0

    def test_single_point(self):
        analyzer = self._make_analyzer()
        dd, dd_pct, duration = analyzer._calculate_drawdown([{"value": 100}])
        assert dd == 0.0


# ── _calculate_trade_stats 测试 ───────────────────────────────────────────


class TestCalculateTradeStats:
    def _make_analyzer(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        return PerformanceAnalyzer(MagicMock(), MagicMock())

    def test_empty_trades(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceMetrics

        analyzer = self._make_analyzer()
        metrics = PerformanceMetrics()
        analyzer._calculate_trade_stats([], metrics)
        assert metrics.total_trades == 0

    def test_profit_and_loss_trades(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceMetrics

        analyzer = self._make_analyzer()
        metrics = PerformanceMetrics()
        trades = [
            {"side": "buy", "price": 10.0, "volume": 100},
            {"side": "buy", "price": 20.0, "volume": 100},
            {"side": "sell", "pnl": 500, "holding_days": 5},
            {"side": "sell", "pnl": -200, "holding_days": 3},
        ]
        analyzer._calculate_trade_stats(trades, metrics)
        assert metrics.total_trades == 2
        assert metrics.profit_trades == 1
        assert metrics.loss_trades == 1
        assert metrics.win_rate == 0.5
        assert metrics.avg_profit == 500.0
        assert metrics.avg_loss == 200.0
        assert metrics.profit_loss_ratio == 2.5
        assert metrics.avg_holding_days == 4.0

    def test_only_profit_trades(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceMetrics

        analyzer = self._make_analyzer()
        metrics = PerformanceMetrics()
        trades = [
            {"side": "buy", "price": 10, "volume": 100},
            {"side": "sell", "pnl": 300, "holding_days": 2},
        ]
        analyzer._calculate_trade_stats(trades, metrics)
        assert metrics.total_trades == 1
        assert metrics.profit_trades == 1
        assert metrics.loss_trades == 0
        assert metrics.win_rate == 1.0
        assert metrics.avg_loss == 0.0
        assert metrics.profit_loss_ratio == 0.0  # avg_loss is 0


# ── analyze 测试 ───────────────────────────────────────────────────────────


class TestAnalyze:
    def _make_analyzer(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import PerformanceAnalyzer

        return PerformanceAnalyzer(MagicMock(), MagicMock())

    def test_basic_analysis(self):
        analyzer = self._make_analyzer()
        equity = [{"value": 100 + i} for i in range(30)]
        trades = [
            {"side": "buy", "price": 10, "volume": 100},
            {"side": "sell", "pnl": 500, "holding_days": 5},
        ]
        metrics = analyzer.analyze(100000, 102900, trades, equity)

        assert metrics.initial_capital == 100000
        assert metrics.final_value == 102900
        assert metrics.total_return > 0
        assert metrics.total_trades == 1

    def test_zero_initial_capital(self):
        analyzer = self._make_analyzer()
        equity = [{"value": 100}]
        metrics = analyzer.analyze(0, 100, [], equity)
        assert metrics.total_return == 0

    def test_single_day_equity(self):
        analyzer = self._make_analyzer()
        equity = [{"value": 100}]
        metrics = analyzer.analyze(100, 100, [], equity)
        assert metrics.annual_return == 0.0


# ── create_analyzer 测试 ──────────────────────────────────────────────────


class TestCreateAnalyzer:
    def _ensure_analyzers(self):
        """Mock analyzer classes missing in some backtrader versions."""
        import backtrader as bt

        for name in ("Value", "GrossLeverage"):
            if not hasattr(bt.analyzers, name):
                setattr(bt.analyzers, name, type(name, (), {}))

    def test_returns_tuple(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import create_analyzer

        self._ensure_analyzers()
        analyzers = create_analyzer()
        assert isinstance(analyzers, tuple)
        assert len(analyzers) > 0

    def test_contains_expected_analyzers(self):
        import backtrader as bt

        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import create_analyzer

        self._ensure_analyzers()
        analyzers = create_analyzer()
        assert bt.analyzers.SharpeRatio in analyzers
        assert bt.analyzers.DrawDown in analyzers
        assert bt.analyzers.TradeAnalyzer in analyzers
        assert bt.analyzers.Returns in analyzers
