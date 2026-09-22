"""run_backtest 及额外边缘用例测试。

从 test_backtrader_misc_boost.py 拆分而来（原文件 2489 行，按功能模块拆分）。
"""

import logging
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

logger = logging.getLogger(__name__)


# --- engine module constants and run_backtest ---


class TestRunBacktest:
    def test_run_backtest_not_available(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine import engine

        old_available = engine._BACKTRADER_AVAILABLE
        engine._BACKTRADER_AVAILABLE = False
        with pytest.raises(ImportError):
            engine.run_backtest(symbol="TEST")
        engine._BACKTRADER_AVAILABLE = old_available


# --- additional edge case tests ---


@pytest.mark.skip(reason="Mock对象与比较运算符不兼容")
class TestEngineApplyCommissionSettings:
    def test_stock_a_share_template(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        engine._cerebro = MagicMock()
        engine.commission = 0.001
        engine.commission_options = {"template": "stock_a_share"}
        engine._meta = {}
        engine._apply_commission_settings()
        engine._cerebro.broker.addcommissioninfo.assert_called_once()

    def test_futures_value_template(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        engine._cerebro = MagicMock()
        engine.commission = 0.0001
        engine.commission_options = {"template": "futures_value"}
        engine._meta = {}
        engine._apply_commission_settings()
        engine._cerebro.broker.addcommissioninfo.assert_called_once()

    def test_futures_fixed_template(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        engine._cerebro = MagicMock()
        engine.commission = 5.0
        engine.commission_options = {"template": "futures_fixed", "futures_fee_per_lot": 5.0}
        engine._meta = {}
        engine._apply_commission_settings()
        engine._cerebro.broker.addcommissioninfo.assert_called_once()


class TestEngineApplySlippage:
    def test_no_slippage(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        engine._cerebro = MagicMock()
        engine.broker_options = {"slippage_mode": "none", "slippage_value": 0}
        engine._apply_slippage_settings()
        engine._cerebro.broker.set_slippage_fixed.assert_not_called()
        engine._cerebro.broker.set_slippage_perc.assert_not_called()

    def test_fixed_slippage(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        engine._cerebro = MagicMock()
        engine.broker_options = {"slippage_mode": "fixed", "slippage_value": 0.01}
        engine._apply_slippage_settings()
        engine._cerebro.broker.set_slippage_fixed.assert_called_once()

    def test_percent_slippage(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        engine._cerebro = MagicMock()
        engine.broker_options = {"slippage_mode": "percent", "slippage_value": 0.1}
        engine._apply_slippage_settings()
        engine._cerebro.broker.set_slippage_perc.assert_called_once()


class TestEngineApplyLiquidity:
    def test_no_liquidity(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        engine._cerebro = MagicMock()
        engine.broker_options = {"liquidity_limit_mode": "none"}
        engine._apply_liquidity_settings()
        engine._cerebro.broker.set_filler.assert_not_called()


class TestEngineExecutionSettings:
    def test_cheat_on_close(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        engine._cerebro = MagicMock()
        engine.execution_mode = "cheat_on_close"
        engine._apply_execution_settings()
        engine._cerebro.broker.set_coc.assert_called_once_with(True)

    def test_cheat_on_open(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        engine._cerebro = MagicMock()
        engine.execution_mode = "cheat_on_open"
        engine._apply_execution_settings()
        engine._cerebro.broker.set_coo.assert_called_once_with(True)

    def test_default_mode(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        engine._cerebro = MagicMock()
        engine.execution_mode = "default"
        engine._apply_execution_settings()
        engine._cerebro.broker.set_coc.assert_not_called()
        engine._cerebro.broker.set_coo.assert_not_called()


class TestEnsureStrategyRuntimeState:
    def test_adds_missing_attributes(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        mock_strat = MagicMock(spec=[])
        mock_strat.trades = "exists"
        # Remove other attributes
        engine._ensure_strategy_runtime_state(mock_strat)
        assert mock_strat._buy_price == 0
        assert mock_strat._initial_cash is None
        assert mock_strat.trades == "exists"  # Not overwritten

    def test_preserves_existing(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktraderEngine

        engine = BacktraderEngine.__new__(BacktraderEngine)
        mock_strat = MagicMock()
        mock_strat.trades = [1, 2, 3]
        mock_strat._kline_data = [{"a": 1}]
        engine._ensure_strategy_runtime_state(mock_strat)
        assert mock_strat.trades == [1, 2, 3]


class TestWrapStrategyWithRuntimeState:
    def test_wraps_class(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.engine import BacktraderEngine

        class DummyStrategy:
            pass

        Wrapped = BacktraderEngine._wrap_strategy_with_runtime_state(DummyStrategy)
        assert Wrapped.__name__ == "DummyStrategy"
        obj = Wrapped.__new__(Wrapped)
        assert hasattr(obj, "trades")
        assert isinstance(obj.trades, list)


class TestPerformanceAnalyzerTradeStatsEdgeCases:
    def test_empty_trades(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import (
            PerformanceAnalyzer,
            PerformanceMetrics,
        )

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())
        metrics = PerformanceMetrics()
        analyzer._calculate_trade_stats([], metrics)
        assert metrics.total_trades == 0

    def test_only_buys(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import (
            PerformanceAnalyzer,
            PerformanceMetrics,
        )

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())
        metrics = PerformanceMetrics()
        trades = [{"side": "buy"}, {"side": "buy"}]
        analyzer._calculate_trade_stats(trades, metrics)
        assert metrics.total_trades == 0

    def test_uneven_buy_sell(self):
        from backend.src.apps.backtest.infrastructure.backtrader_engine.analyzers import (
            PerformanceAnalyzer,
            PerformanceMetrics,
        )

        analyzer = PerformanceAnalyzer(MagicMock(), MagicMock())
        metrics = PerformanceMetrics()
        trades = [
            {"side": "buy"},
            {"side": "sell", "pnl": 100, "holding_days": 5},
            {"side": "buy"},
        ]
        analyzer._calculate_trade_stats(trades, metrics)
        # Only 1 pair matched
        assert metrics.total_trades == 1
        assert metrics.avg_holding_days == 5.0


class TestSanitizeSsePayloadEdgeCases:
    def test_pd_timestamp(self):
        from backend.utils.sse import sanitize_sse_payload

        ts = pd.Timestamp("2024-06-15")
        result = sanitize_sse_payload(ts)
        assert isinstance(result, str)

    def test_numpy_bool(self):
        from backend.utils.sse import sanitize_sse_payload

        result = sanitize_sse_payload(np.bool_(True))
        assert isinstance(result, (bool, int))

    def test_empty_dict(self):
        from backend.utils.sse import sanitize_sse_payload

        assert sanitize_sse_payload({}) == {}

    def test_empty_list(self):
        from backend.utils.sse import sanitize_sse_payload

        assert sanitize_sse_payload([]) == []

    def test_mixed_dict(self):
        from backend.utils.sse import sanitize_sse_payload

        result = sanitize_sse_payload(
            {
                "str": "hello",
                "int": 42,
                "float": np.float64(3.14),
                "none": None,
                "list": [1, np.int32(2)],
            }
        )
        assert result["str"] == "hello"
        assert result["int"] == 42
        assert result["none"] is None


class TestCreateMultiSymbolMockFeeds:
    def test_with_mock(self):
        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds.bt") as mock_bt:
            mock_feed_cls = MagicMock()
            mock_bt.feeds.PandasData = mock_feed_cls
            from backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds import (
                create_multi_symbol_mock_feeds,
            )

            feeds = create_multi_symbol_mock_feeds(["TEST.SZ"], "2024-01-01", "2024-01-31")
            assert len(feeds) == 1
            assert feeds[0][0] == "TEST.SZ"
