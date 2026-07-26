#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Dual Moving Average Crossover Strategy Runner."""

import sys
from pathlib import Path

# Allow standalone execution: python 002_dual_ma/run.py
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from _shared import (
    add_standard_analyzers,
    add_trade_logger,
    create_cerebro,
    load_config,
    resolve_data_path,
    run_and_report,
)

# Import strategy class
from strategy_dual_ma import ExtendPandasFeed, TwoMAStrategy

BASE_DIR = Path(__file__).resolve().parent


def load_bond_data(filename: str = "113013.csv") -> pd.DataFrame:
    """Load convertible bond data"""
    df = pd.read_csv(resolve_data_path(filename))
    df.columns = [
        "symbol",
        "bond_symbol",
        "datetime",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "pure_bond_value",
        "convert_value",
        "pure_bond_premium_rate",
        "convert_premium_rate",
    ]
    df["datetime"] = pd.to_datetime(df["datetime"])
    df = df.set_index("datetime")
    df = df.drop(["symbol", "bond_symbol"], axis=1)
    df = df.dropna()
    df = df.astype("float")
    return df


def run():
    """Run strategy backtest"""
    config = load_config()

    # Create cerebro
    cerebro = create_cerebro(config)

    # Add strategy (load parameters from config)
    params = config.get("params", {})
    cerebro.addstrategy(TwoMAStrategy, **params)

    # Load data
    data_config = config.get("data", {})
    symbol = data_config.get("symbol", "113013")
    print(f"Loading bond data: {symbol}.csv...")
    df = load_bond_data(f"{symbol}.csv")
    print(f"Data range: {df.index[0]} to {df.index[-1]}, total {len(df)} records")

    # Add data
    feed = ExtendPandasFeed(dataname=df)
    cerebro.adddata(feed, name=symbol)

    # Add analyzers and logger
    add_standard_analyzers(cerebro, prefix="my_", add_total_value=True)
    add_trade_logger(cerebro)

    # Run backtest
    print("Starting backtest...")
    results = run_and_report(cerebro, title="Dual MA Backtest Results", prefix="my_")

    # **Critical**: Identical assertions from original test file
    strat = results["strat"]
    assert strat.bar_num == 1424, f"Expected bar_num=1424, got {strat.bar_num}"
    assert strat.buy_count == 52, f"Expected buy_count=52, got {strat.buy_count}"
    assert strat.sell_count == 51, f"Expected sell_count=51, got {strat.sell_count}"
    assert results["total_trades"] == 51, f"Expected total_trades=51, got {results['total_trades']}"
    assert abs(results["sharpe_ratio"] - (-0.4876104524755018)) < 1e-6, (
        f"Expected sharpe_ratio=-0.4876104524755018, got {results['sharpe_ratio']}"
    )
    assert abs(results["annual_return"] - (-0.02770615921670656)) < 1e-6, (
        f"Expected annual_return=-0.02770615921670656, got {results['annual_return']}"
    )
    # max_drawdown: run_and_report returns raw drawdown (e.g. 23.265), need /100
    assert abs(results["max_drawdown"] / 100 - 0.23265126671771275) < 1e-6, (
        f"Expected max_drawdown=0.23265126671771275, got {results['max_drawdown'] / 100}"
    )
    assert abs(results["final_value"] - 85129.07932299998) < 0.01, (
        f"Expected final_value=85129.07932299998, got {results['final_value']}"
    )

    print("\nAll tests passed!")
    return results["strat"]


if __name__ == "__main__":
    print("=" * 60)
    print("Dual Moving Average Strategy Backtest")
    print("=" * 60)
    run()
