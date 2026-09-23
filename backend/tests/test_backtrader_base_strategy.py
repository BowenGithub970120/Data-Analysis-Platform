"""
单元测试: backend/backtrader_engine/strategies/base.py

覆盖要点：
- BaseStrategy 初始化和 bootstrap
- _record_kline, _record_equity
- record_signal
- buy/sell/close signal recording
- _create_trade_row
- _open_position_trade, _close_position_trade
- notify_order
- get_kline_data, get_trades, get_equity_curve, get_drawdown_curve
- get_meta
"""

from datetime import date
from unittest.mock import MagicMock

import pytest

# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture
def strategy():
    """Create a minimal BaseStrategy instance (without full bt setup)"""
    from backend.src.apps.backtrader_engine.strategies.base import BaseStrategy

    # We need to create the strategy in a way that doesn't require full bt init
    # Just test the methods directly
    class TestStrategy(BaseStrategy):
        pass

    # Manually bootstrap without bt infrastructure
    strat = object.__new__(TestStrategy)
    strat._bootstrap_runtime_state()
    return strat


@pytest.fixture
def strategy_with_broker(strategy):
    """Strategy with mocked broker and data"""
    strategy.broker = MagicMock()
    strategy.broker.getvalue.return_value = 100000
    strategy.datas = [MagicMock()]
    strategy.datas[0].datetime.date.return_value = date(2024, 1, 15)
    strategy.datas[0].open = [10.0]
    strategy.datas[0].high = [11.0]
    strategy.datas[0].low = [9.0]
    strategy.datas[0].close = [10.5]
    strategy.datas[0].volume = [100000]
    return strategy


# ── Bootstrap 测试 ──────────────────────────────────────────────────────────


class TestBootstrap:
    def test_initializes_all_state(self):
        from backend.src.apps.backtrader_engine.strategies.base import BaseStrategy

        class TestStrat(BaseStrategy):
            pass

        strat = object.__new__(TestStrat)
        strat._bootstrap_runtime_state()
        assert strat.trades == []
        assert strat._open_trade is None
        assert strat._pending_order_refs == set()
        assert strat._pending_signal_log == []
        assert strat._kline_data == []
        assert strat._indicator_data == {}
        assert strat._equity_curve == []
        assert strat._drawdown_curve == []
        assert strat._initial_cash is None
        assert strat._data_count == 0


# ── Record tests ────────────────────────────────────────────────────────────


class TestRecordKline:
    def test_records_kline(self, strategy_with_broker):
        strategy_with_broker._record_kline()
        assert len(strategy_with_broker._kline_data) == 1
        entry = strategy_with_broker._kline_data[0]
        assert entry["date"] == "2024-01-15"
        assert entry["open"] == 10.0
        assert entry["high"] == 11.0
        assert entry["close"] == 10.5

    def test_multiple_records(self, strategy_with_broker):
        strategy_with_broker._record_kline()
        strategy_with_broker._record_kline()
        assert len(strategy_with_broker._kline_data) == 2


class TestRecordEquity:
    def test_records_equity(self, strategy_with_broker):
        strategy_with_broker._record_equity()
        assert len(strategy_with_broker._equity_curve) == 1
        entry = strategy_with_broker._equity_curve[0]
        assert entry["date"] == "2024-01-15"
        assert entry["value"] == 100000.0


class TestRecordSignal:
    def test_record_signal_buy(self, strategy_with_broker):
        strategy_with_broker.record_signal("buy", reason="cross above")
        assert len(strategy_with_broker._pending_signal_log) == 1
        sig = strategy_with_broker._pending_signal_log[0]
        assert sig["side"] == "buy"
        assert sig["reason"] == "cross above"
        assert sig["size"] is None

    def test_record_signal_with_size(self, strategy_with_broker):
        strategy_with_broker.record_signal("sell", size=100)
        sig = strategy_with_broker._pending_signal_log[0]
        assert sig["size"] == 100.0

    def test_record_signal_case(self, strategy_with_broker):
        strategy_with_broker.record_signal("BUY")
        sig = strategy_with_broker._pending_signal_log[0]
        assert sig["side"] == "buy"  # lowercased


# ── _create_trade_row 测试 ─────────────────────────────────────────────────


class TestCreateTradeRow:
    def test_basic_row(self, strategy_with_broker):
        dt = date(2024, 1, 15)
        row = strategy_with_broker._create_trade_row(
            dt=dt,
            side="buy",
            price=10.5,
            volume=100,
            commission=5.0,
        )
        assert row["date"] == "2024-01-15"
        assert row["side"] == "buy"
        assert row["price"] == 10.5
        assert row["volume"] == 100
        assert row["amount"] == 1050.0
        assert row["commission"] == 5.0
        assert row["pnl"] == 0.0
        assert row["holding_days"] == 0

    def test_with_pnl(self, strategy_with_broker):
        dt = date(2024, 1, 15)
        row = strategy_with_broker._create_trade_row(
            dt=dt,
            side="sell",
            price=12.0,
            volume=100,
            commission=5.0,
            pnl=150.0,
            pnl_rate=1.43,
            holding_days=5,
        )
        assert row["pnl"] == 150.0
        assert row["pnl_rate"] == 1.43
        assert row["holding_days"] == 5

    def test_fractional_volume(self, strategy_with_broker):
        dt = date(2024, 1, 15)
        row = strategy_with_broker._create_trade_row(
            dt=dt,
            side="buy",
            price=10.0,
            volume=100.5,
            commission=5.0,
        )
        assert row["volume"] == 100.5


# ── _open_position_trade 测试 ──────────────────────────────────────────────


class TestOpenPositionTrade:
    def test_open_buy(self, strategy_with_broker):
        dt = date(2024, 1, 15)
        order = MagicMock()
        order.executed.size = 100
        order.executed.price = 10.5
        order.executed.comm = 5.0

        strategy_with_broker._open_position_trade(order, dt)

        assert strategy_with_broker._open_trade is not None
        assert strategy_with_broker._open_trade["side"] == "buy"
        assert strategy_with_broker._open_trade["price"] == 10.5
        assert strategy_with_broker._open_trade["volume"] == 100
        assert len(strategy_with_broker.trades) == 1

    def test_open_sell_short(self, strategy_with_broker):
        dt = date(2024, 1, 15)
        order = MagicMock()
        order.executed.size = -100
        order.executed.price = 10.5
        order.executed.comm = 5.0

        strategy_with_broker._open_position_trade(order, dt)

        assert strategy_with_broker._open_trade["side"] == "sell"


# ── _close_position_trade 测试 ─────────────────────────────────────────────


class TestClosePositionTrade:
    def test_close_with_profit(self, strategy_with_broker):
        dt = date(2024, 1, 15)
        # First open a position (adds 1 trade row)
        order = MagicMock()
        order.executed.size = 100
        order.executed.price = 10.0
        order.executed.comm = 5.0
        strategy_with_broker._open_position_trade(order, dt)

        assert len(strategy_with_broker.trades) == 1

        # Now close at 12 (adds 1 more trade row + modifies existing)
        close_dt = date(2024, 1, 20)
        order = MagicMock()
        order.executed.size = -100
        order.executed.price = 12.0
        order.executed.comm = 5.0

        strategy_with_broker._close_position_trade(order, close_dt)

        assert strategy_with_broker._open_trade is None
        assert len(strategy_with_broker.trades) == 2  # open + close

    def test_close_no_open_trade(self, strategy_with_broker):
        dt = date(2024, 1, 15)
        strategy_with_broker._open_trade = None

        order = MagicMock()
        order.executed.size = -100
        order.executed.price = 12.0
        order.executed.comm = 5.0

        strategy_with_broker._close_position_trade(order, dt)
        assert strategy_with_broker._open_trade is None


# ── Getter methods 测试 ────────────────────────────────────────────────────


class TestGetterMethods:
    def test_get_kline_data(self, strategy_with_broker):
        strategy_with_broker._record_kline()
        data = strategy_with_broker.get_kline_data()
        assert len(data) == 1

    def test_get_trades(self, strategy_with_broker):
        dt = date(2024, 1, 15)
        order = MagicMock()
        order.executed.size = 100
        order.executed.price = 10.0
        order.executed.comm = 5.0
        strategy_with_broker._open_position_trade(order, dt)
        assert len(strategy_with_broker.get_trades()) == 1

    def test_get_equity_curve(self, strategy_with_broker):
        strategy_with_broker._record_equity()
        assert len(strategy_with_broker.get_equity_curve()) == 1

    def test_get_drawdown_curve_empty(self, strategy_with_broker):
        assert strategy_with_broker.get_drawdown_curve() == []

    def test_get_drawdown_curve_with_data(self, strategy_with_broker):
        strategy_with_broker._equity_curve = [
            {"date": "2024-01-01", "value": 100},
            {"date": "2024-01-02", "value": 95},
            {"date": "2024-01-03", "value": 105},
        ]
        dd = strategy_with_broker.get_drawdown_curve()
        assert len(dd) == 3
        assert dd[0]["drawdown"] == 0.0
        assert dd[1]["drawdown"] == pytest.approx(-5.0)
        assert dd[2]["drawdown"] == pytest.approx(0.0)

    def test_get_meta(self, strategy_with_broker):
        strategy_with_broker.record_signal("buy")
        meta = strategy_with_broker.get_meta()
        assert meta["signal_count"] == 1
        assert len(meta["signals"]) == 1
        assert meta["pending_order_count"] == 0

    def test_get_indicators(self, strategy_with_broker):
        strategy_with_broker._indicator_data = {"sma": [10, 11, 12]}
        assert strategy_with_broker.get_indicators()["sma"] == [10, 11, 12]


# ── notify_order 测试 ──────────────────────────────────────────────────────


class TestNotifyOrder:
    def test_submitted_order_ignored(self, strategy_with_broker):
        order = MagicMock()
        order.status = order.Submitted = 0
        order.Accepted = 1
        order.ref = 1

        strategy_with_broker.notify_order(order)
        assert len(strategy_with_broker.trades) == 0

    def test_canceled_order(self, strategy_with_broker):
        order = MagicMock()
        order.Canceled = 4
        order.Margin = 5
        order.Rejected = 6
        order.Submitted = 0
        order.Accepted = 1
        order.status = order.Canceled
        order.ref = 1

        strategy_with_broker._pending_order_refs.add(1)
        strategy_with_broker.notify_order(order)
        assert 1 not in strategy_with_broker._pending_order_refs


# ── start 测试 ─────────────────────────────────────────────────────────────


class TestStart:
    def test_sets_initial_cash(self, strategy_with_broker):
        assert strategy_with_broker._initial_cash is None
        strategy_with_broker.start()
        assert strategy_with_broker._initial_cash == 100000

    def test_does_not_override(self, strategy_with_broker):
        strategy_with_broker._initial_cash = 50000
        strategy_with_broker.start()
        assert strategy_with_broker._initial_cash == 50000
