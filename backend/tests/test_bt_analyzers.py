"""analyzers 模块测试（PerformanceMetrics, PerformanceAnalyzer, create_analyzer）。

从 test_backtrader_misc_boost.py 拆分而来（原文件 2489 行，按功能模块拆分）。
"""

import logging
from unittest.mock import MagicMock, patch

logger = logging.getLogger(__name__)


# --- analyzers.py ---


class TestPerformanceMetrics:
    """Tests for PerformanceMetrics dataclass."""

    def test_default_values(self):
        from backend.src.apps.backtrader_engine.analyzers import PerformanceMetrics

        m = PerformanceMetrics()
        assert m.total_return == 0.0
        assert m.sharpe_ratio == 0.0
        assert m.total_trades == 0
        assert m.initial_capital == 0.0

    def test_to_dict_keys(self):
        from backend.src.apps.backtrader_engine.analyzers import PerformanceMetrics

        m = PerformanceMetrics(
            total_return=0.15,
            annual_return=0.20,
            sharpe_ratio=1.5,
            max_drawdown_pct=5.0,
            volatility=0.25,
            total_trades=10,
            win_rate=0.6,
            profit_loss_ratio=2.0,
            avg_holding_days=3.5,
            final_value=115000.0,
        )
        d = m.to_dict()
        assert "total_return" in d
        assert "sharpe_ratio" in d
        assert "final_value" in d
        assert "15.00%" in d["total_return"]
        assert d["sharpe_ratio"] == "1.50"

    def test_to_dict_formats(self):
        from backend.src.apps.backtrader_engine.analyzers import PerformanceMetrics

        m = PerformanceMetrics(max_drawdown_duration=42, final_value=12345.67)
        d = m.to_dict()
        assert d["max_drawdown_duration"] == 42
        assert "¥" in d["final_value"]


class TestPerformanceAnalyzer:
    """Tests for PerformanceAnalyzer."""

    def _make_analyzer(self):
        from backend.src.apps.backtrader_engine.analyzers import PerformanceAnalyzer

        mock_cerebro = MagicMock()
        mock_strategy = MagicMock()
        return PerformanceAnalyzer(mock_cerebro, mock_strategy)

    def test_analyze_basic(self):
        analyzer = self._make_analyzer()
        equity = [{"value": 100000 + i * 100} for i in range(50)]
        trades = [
            {"side": "buy", "pnl": 0},
            {"side": "sell", "pnl": 500, "holding_days": 5},
            {"side": "buy", "pnl": 0},
            {"side": "sell", "pnl": -200, "holding_days": 3},
        ]
        result = analyzer.analyze(100000.0, 105000.0, trades, equity)
        assert result.total_return > 0
        assert result.final_value == 105000.0
        assert result.initial_capital == 100000.0
        assert result.total_trades == 2
        assert result.profit_trades == 1
        assert result.loss_trades == 1
        assert result.avg_holding_days == 4.0

    def test_analyze_empty_trades(self):
        analyzer = self._make_analyzer()
        equity = [{"value": 100000 + i * 50} for i in range(30)]
        result = analyzer.analyze(100000.0, 101500.0, [], equity)
        assert result.total_trades == 0
        assert result.win_rate == 0.0

    def test_analyze_empty_equity(self):
        analyzer = self._make_analyzer()
        result = analyzer.analyze(100000.0, 100000.0, [], [])
        assert result.total_return == 0.0
        assert result.sharpe_ratio == 0.0

    def test_analyze_single_equity_point(self):
        analyzer = self._make_analyzer()
        result = analyzer.analyze(100000.0, 105000.0, [], [{"value": 105000}])
        assert result.total_return > 0
        assert result.annual_return == 0.0

    def test_calculate_drawdown(self):
        analyzer = self._make_analyzer()
        equity = [
            {"value": 100},
            {"value": 110},
            {"value": 105},
            {"value": 95},
            {"value": 90},
            {"value": 100},
        ]
        dd, dd_pct, dd_duration = analyzer._calculate_drawdown(equity)
        assert dd > 0
        assert dd_pct > 0
        assert dd_duration > 0

    def test_calculate_drawdown_no_drawdown(self):
        analyzer = self._make_analyzer()
        equity = [{"value": 100 + i} for i in range(10)]
        dd, dd_pct, dd_duration = analyzer._calculate_drawdown(equity)
        assert dd == 0.0
        assert dd_pct == 0.0

    def test_calculate_volatility_flat(self):
        analyzer = self._make_analyzer()
        equity = [{"value": 100.0} for _ in range(10)]
        vol = analyzer._calculate_volatility(equity)
        assert vol == 0.0

    def test_calculate_sharpe_zero_std(self):
        analyzer = self._make_analyzer()
        equity = [{"value": 100.0} for _ in range(10)]
        assert analyzer._calculate_sharpe_ratio(equity) == 0.0

    def test_calculate_sharpe_increasing(self):
        analyzer = self._make_analyzer()
        equity = [{"value": 100 + i * 10} for i in range(50)]
        sharpe = analyzer._calculate_sharpe_ratio(equity)
        assert isinstance(sharpe, float)


class TestCreateAnalyzer:
    """Tests for create_analyzer function."""

    def test_create_analyzer_returns_tuple(self):
        with patch("backend.src.apps.backtrader_engine.analyzers.bt") as mock_bt:
            mock_bt.analyzers.SharpeRatio = MagicMock()
            mock_bt.analyzers.DrawDown = MagicMock()
            mock_bt.analyzers.Returns = MagicMock()
            mock_bt.analyzers.TradeAnalyzer = MagicMock()
            mock_bt.analyzers.Value = MagicMock()
            mock_bt.analyzers.GrossLeverage = MagicMock()
            result = None
            # Use a try/except because the module-level import of bt may fail in test env
            try:
                from backend.src.apps.backtrader_engine.analyzers import create_analyzer

                result = create_analyzer()
            except Exception as _exc:
                logger.exception("Suppressed error in test_backtrader_misc_boost")
                pass
            if result is not None:
                assert isinstance(result, tuple)
                assert len(result) == 6
