#!/usr/bin/env python
"""Strategy Runner - MarketSentimentStrategy."""

import sys
from pathlib import Path

# Allow standalone execution: python 120_market_sentiment_stability/run.py
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import backtrader as bt
import pandas as pd

from _shared import (
    add_standard_analyzers,
    add_trade_logger,
    create_cerebro,
    load_config,
    resolve_data_path,
    run_and_report,
)

from strategy_market_sentiment_stability import MarketSentimentStrategy

BASE_DIR = Path(__file__).resolve().parent


def load_ohlcv(filename: str) -> pd.DataFrame:
    """Load an OHLCV csv file (datetime index + open/high/low/close/volume)."""
    df = pd.read_csv(resolve_data_path(filename))
    if "datetime" in df.columns:
        df["datetime"] = pd.to_datetime(df["datetime"])
        df = df.set_index("datetime")
    df = df[["open", "high", "low", "close", "volume"]]
    return df.dropna().astype("float")


def run():
    """Run strategy backtest."""
    config = load_config()

    cerebro = create_cerebro(config)
    cerebro.addstrategy(MarketSentimentStrategy, **config.get("params", {}))

    data_config = config.get("data", {})
    symbol = data_config.get("symbol", "IF")
    filename = f"{symbol}.csv"
    print(f"Loading data: {filename}...")
    df = load_ohlcv(filename)
    print(f"Data range: {df.index[0]} to {df.index[-1]}, total {len(df)} records")

    cerebro.adddata(bt.feeds.PandasData(dataname=df), name=symbol)

    add_standard_analyzers(cerebro, prefix="my_", add_total_value=True)
    add_trade_logger(cerebro)

    print("Starting backtest...")
    return run_and_report(cerebro, title="Market Sentiment Stability Backtest Results", prefix="my_")


if __name__ == "__main__":
    run()
