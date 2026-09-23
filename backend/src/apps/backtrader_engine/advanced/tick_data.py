"""
Tick Data Support
=================
Tick 级数据支持：
- 数据结构：Tick = (timestamp, price, volume, side)
- 持久化：tick_data 表（已存在，见 easyxt_core）
- K线聚合：tick → 1min / 5min / 日线

对标：ArcticDB / InfluxDB
MVP 范围：CSV 导入 + 内存聚合 + 回测接口
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class Tick:
    """单条 Tick 数据"""

    timestamp: pd.Timestamp
    price: float
    volume: float
    side: str = "unknown"  # 'buy' / 'sell' / 'unknown'

    def to_dict(self) -> dict[str, Any]:
        return {"timestamp": self.timestamp.isoformat(), "price": self.price, "volume": self.volume, "side": self.side}


def ticks_from_dataframe(df: pd.DataFrame) -> list[Tick]:
    """
    从 DataFrame 构造 Tick 列表
    期望列：timestamp (datetime), price (float), volume (float), [side]
    """
    if "timestamp" not in df.columns:
        if df.index.name == "timestamp" or isinstance(df.index, pd.DatetimeIndex):
            df = df.reset_index()
            # reset_index 后 timestamp 可能改名（如果 index 无名）
            if "timestamp" not in df.columns and df.columns[0] is not None:
                df = df.rename(columns={df.columns[0]: "timestamp"})
        else:
            raise ValueError("DataFrame 必须包含 timestamp 列或 DatetimeIndex")

    ticks: list[Tick] = []
    for _, row in df.iterrows():
        ticks.append(
            Tick(
                timestamp=pd.Timestamp(row["timestamp"]),
                price=float(row["price"]),
                volume=float(row.get("volume", 0)),
                side=str(row.get("side", "unknown")),
            )
        )
    return ticks


def ticks_from_csv(csv_path: str) -> list[Tick]:
    """从 CSV 文件加载 Tick 数据"""
    df = pd.read_csv(csv_path, parse_dates=["timestamp"])
    return ticks_from_dataframe(df)


def aggregate_ticks_to_ohlcv(ticks: list[Tick], freq: str = "1min") -> pd.DataFrame:
    """
    Tick → OHLCV K线

    Args:
        ticks: Tick 列表
        freq: 周期（'1min' / '5min' / '1H' / '1D'）

    Returns:
        DataFrame with columns: open, high, low, close, volume
    """
    if not ticks:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])

    df = pd.DataFrame([t.to_dict() for t in ticks])
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.set_index("timestamp").sort_index()

    ohlcv = pd.DataFrame(
        {
            "open": df["price"].resample(freq).first(),
            "high": df["price"].resample(freq).max(),
            "low": df["price"].resample(freq).min(),
            "close": df["price"].resample(freq).last(),
            "volume": df["volume"].resample(freq).sum(),
        }
    )
    ohlcv = ohlcv.dropna(subset=["open"])
    return ohlcv


def compute_tick_metrics(ticks: list[Tick]) -> dict[str, Any]:
    """计算 Tick 数据的统计指标"""
    if not ticks:
        return {"n_ticks": 0}

    prices = np.array([t.price for t in ticks])
    volumes = np.array([t.volume for t in ticks])

    if len(prices) < 2:
        return {
            "n_ticks": len(ticks),
            "first_price": float(prices[0]) if len(prices) > 0 else 0.0,
            "last_price": float(prices[0]) if len(prices) > 0 else 0.0,
        }

    returns = np.diff(prices) / prices[:-1]
    spreads = (prices[1:] - prices[:-1]) / prices[:-1]

    return {
        "n_ticks": len(ticks),
        "first_price": float(prices[0]),
        "last_price": float(prices[-1]),
        "min_price": float(np.min(prices)),
        "max_price": float(np.max(prices)),
        "mean_price": float(np.mean(prices)),
        "total_volume": float(np.sum(volumes)),
        "mean_volume": float(np.mean(volumes)),
        "price_volatility": float(np.std(returns)) if len(returns) > 0 else 0.0,
        "mean_abs_return": float(np.mean(np.abs(spreads))) if len(spreads) > 0 else 0.0,
    }


def backtest_on_ticks(
    ticks: list[Tick], signal_fn, freq: str = "1min", initial_capital: float = 1.0, commission_rate: float = 0.0003
) -> dict[str, Any]:
    """
    在 Tick 数据上回测：先聚合成 K线 → 信号 → 仓位 → 在 Tick 上模拟成交

    Args:
        ticks: Tick 列表
        signal_fn: 接收 K线 DataFrame，返回信号 Series（1/0/-1）
        freq: 聚合周期
        initial_capital: 初始资金
        commission_rate: 佣金费率

    Returns:
        回测结果 dict
    """
    from backend.src.apps.backtrader_engine.advanced.vector_engine import vector_backtest

    ohlcv = aggregate_ticks_to_ohlcv(ticks, freq)
    if ohlcv.empty:
        return {"error": "No OHLCV data after aggregation"}

    signals = signal_fn(ohlcv)
    bt = vector_backtest(
        prices=ohlcv["close"], signals=signals, initial_capital=initial_capital, commission_rate=commission_rate
    )

    return {
        "kline_bars": len(ohlcv),
        "freq": freq,
        "metrics": bt.metrics,
        "n_trades": len(bt.trades),
        "equity_curve": bt.equity_curve.tolist()[-100:],  # 仅返回最近 100 个点
    }
