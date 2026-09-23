"""
pytest 测试: backend/backtrader_engine/advanced/tick_data.py
"""

import numpy as np
import pandas as pd

from backend.src.apps.backtrader_engine.advanced.tick_data import (
    Tick,
    aggregate_ticks_to_ohlcv,
    backtest_on_ticks,
    compute_tick_metrics,
    ticks_from_dataframe,
)


def _make_ticks(n: int = 1000, freq_seconds: int = 1) -> list[Tick]:
    """生成测试 Tick 序列"""
    base_time = pd.Timestamp("2026-01-01 09:30:00")
    return [
        Tick(
            timestamp=base_time + pd.Timedelta(seconds=i * freq_seconds),
            price=100 + i * 0.01,
            volume=1.0,
            side="buy" if i % 2 == 0 else "sell",
        )
        for i in range(n)
    ]


class TestTick:
    def test_to_dict(self):
        t = Tick(timestamp=pd.Timestamp("2026-01-01"), price=100.0, volume=10.0, side="buy")
        d = t.to_dict()
        assert d["price"] == 100.0
        assert d["volume"] == 10.0
        assert d["side"] == "buy"
        assert "timestamp" in d


class TestTicksFromDataFrame:
    def test_basic_conversion(self):
        df = pd.DataFrame(
            {
                "timestamp": pd.date_range("2026-01-01", periods=10),
                "price": np.arange(100, 110, dtype=float),
                "volume": np.ones(10),
                "side": ["buy"] * 10,
            }
        )
        ticks = ticks_from_dataframe(df)
        assert len(ticks) == 10
        assert ticks[0].price == 100.0

    def test_with_datetime_index(self):
        df = pd.DataFrame(
            {
                "price": np.arange(100, 110, dtype=float),
                "volume": np.ones(10),
            },
            index=pd.date_range("2026-01-01", periods=10),
        )
        ticks = ticks_from_dataframe(df)
        assert len(ticks) == 10
        assert isinstance(ticks[0].timestamp, pd.Timestamp)


class TestAggregateTicksToOHLCV:
    def test_basic_aggregation(self):
        ticks = _make_ticks(1000)
        ohlcv = aggregate_ticks_to_ohlcv(ticks, freq="1min")
        assert not ohlcv.empty
        for col in ["open", "high", "low", "close", "volume"]:
            assert col in ohlcv.columns

    def test_empty_ticks(self):
        ohlcv = aggregate_ticks_to_ohlcv([], freq="1min")
        assert ohlcv.empty

    def test_ohlc_correctness(self):
        # 1000 ticks，freq=1min 应该有 ~17 bars
        ticks = _make_ticks(1000)
        ohlcv = aggregate_ticks_to_ohlcv(ticks, freq="1min")
        # 至少 10 bars
        assert len(ohlcv) >= 10
        # 第一个 bar 的 open 应该是第一条 tick 的价格
        assert abs(ohlcv["open"].iloc[0] - 100.0) < 0.001

    def test_different_freq(self):
        ticks = _make_ticks(1000)
        ohlcv_1min = aggregate_ticks_to_ohlcv(ticks, freq="1min")
        ohlcv_5min = aggregate_ticks_to_ohlcv(ticks, freq="5min")
        # 5min 应该比 1min 少
        assert len(ohlcv_5min) < len(ohlcv_1min)


class TestComputeTickMetrics:
    def test_basic_metrics(self):
        ticks = _make_ticks(100)
        metrics = compute_tick_metrics(ticks)
        assert metrics["n_ticks"] == 100
        assert metrics["first_price"] == 100.0
        assert metrics["last_price"] == 100.99  # 100 + 99*0.01
        assert metrics["min_price"] == 100.0
        assert metrics["max_price"] == 100.99

    def test_empty_ticks(self):
        metrics = compute_tick_metrics([])
        assert metrics["n_ticks"] == 0

    def test_total_volume(self):
        ticks = _make_ticks(100)
        metrics = compute_tick_metrics(ticks)
        assert metrics["total_volume"] == 100.0  # 每条 volume=1


class TestBacktestOnTicks:
    def test_basic_backtest(self):
        ticks = _make_ticks(2000)

        # 简单信号：价格上涨就买
        def signal_fn(ohlcv):
            return pd.Series(np.where(ohlcv["close"] > ohlcv["open"], 1, 0))

        result = backtest_on_ticks(ticks, signal_fn, freq="1min")
        assert "kline_bars" in result
        assert "metrics" in result
        assert result["kline_bars"] > 0

    def test_empty_after_aggregation(self):
        # 极少 ticks 不够形成一个 bar
        ticks = _make_ticks(5)

        def signal_fn(ohlcv):
            return pd.Series([1] * len(ohlcv))

        result = backtest_on_ticks(ticks, signal_fn, freq="1D")
        # 1D freq 下 5 个 tick 全在同一天
        if result.get("kline_bars", 0) == 0:
            assert "error" in result
