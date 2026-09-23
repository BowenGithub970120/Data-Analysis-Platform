#!/usr/bin/env python
"""MACD+EMA Futures Trend Strategy Runner."""

import datetime
from pathlib import Path

import backtrader as bt
import pandas as pd
from backtrader.comminfo import ComminfoFuturesPercent

# Import strategy class
from strategy_macd_ema_fase import MacdEmaStrategy, RbPandasFeed

BASE_DIR = Path(__file__).resolve().parent


import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import add_standard_analyzers, add_trade_logger, load_config, resolve_data_path, run_and_report


def load_rb_data(filename: str = "rb/RB99.csv") -> pd.DataFrame:
    """Loadrebar futuresData"""
    data_kwargs = dict(
        fromdate=datetime.datetime(2010, 1, 1),
        todate=datetime.datetime(2020, 12, 31),
    )

    df = pd.read_csv(resolve_data_path(filename))
    # Only keep these columns
    df = df[["datetime", "open", "high", "low", "close", "volume", "openinterest"]]
    # Set datetime as index
    df.index = pd.to_datetime(df["datetime"])
    df = df[["open", "high", "low", "close", "volume", "openinterest"]]
    df = df[(df.index <= data_kwargs["todate"]) & (df.index >= data_kwargs["fromdate"])]
    return df


def run():
    """Run strategy backtest"""
    config = load_config()

    # Create cerebro
    cerebro = bt.Cerebro(stdstats=True)

    # Add strategy (load parameters from config)
    params = config.get("params", {})
    cerebro.addstrategy(MacdEmaStrategy, **params)

    # Load data
    data_config = config.get("data", {})
    symbol = data_config.get("symbol", "RB99")
    print(f"Loading rebar futures data: {symbol}.csv...")
    df = load_rb_data(f"rb/{symbol}.csv")
    print(f"Data range: {df.index[0]} to {df.index[-1]}, total {len(df)} records")

    # Use RbPandasFeed to load data
    name = symbol
    feed = RbPandasFeed(dataname=df)
    cerebro.adddata(feed, name=name)

    # Set contract trading information
    bt_config = config.get("backtest", {})
    comm = ComminfoFuturesPercent(
        commission=bt_config.get("commission", 0.0002),
        margin=bt_config.get("margin", 0.1),
        mult=bt_config.get("multiplier", 10),
    )
    cerebro.broker.addcommissioninfo(comm, name=name)
    cerebro.broker.setcash(bt_config.get("initial_cash", 50000.0))

    add_standard_analyzers(cerebro, prefix="my_", add_total_value=True)
    add_trade_logger(cerebro)

    # Run backtest

    # Run backtest and get results
    results = run_and_report(cerebro, prefix="my_", rnorm_key="rnorm")
    strat = results["strat"]
    sharpe_ratio = results["sharpe_ratio"]
    annual_return = results["annual_return"]
    max_drawdown = results["max_drawdown"]
    total_trades = results["total_trades"]
    final_value = results["final_value"]
    # **Critical**: Identical assertions from original test file
    assert strat.bar_num == 28069, f"Expected bar_num=28069, got {strat.bar_num}"
    assert strat.buy_count == 1008, f"Expected buy_count=1008, got {strat.buy_count}"
    assert strat.sell_count == 1008, f"Expected sell_count=1008, got {strat.sell_count}"
    assert total_trades == 1008, f"Expected total_trades=1008, got {total_trades}"
    assert abs(sharpe_ratio - (-0.4094093376341401)) < 1e-6, (
        f"Expected sharpe_ratio=-0.4094093376341401, got {sharpe_ratio}"
    )
    assert abs(annual_return - (-0.016850037618788616)) < 1e-6, (
        f"Expected annual_return=-0.016850037618788616, got {annual_return}"
    )
    assert abs(max_drawdown - 0.3294344677230617) < 1e-6, (
        f"Expected max_drawdown=0.3294344677230617, got {max_drawdown}"
    )
    assert abs(final_value - 41589.93032683378) < 0.01, f"Expected final_value=41589.93032683378, got {final_value}"

    print("\nAll tests passed!")
    return results


if __name__ == "__main__":
    print("=" * 60)
    print("MACD EMA Futures Strategy Backtest")
    print("=" * 60)
    run()
