"""Run script for TimeLine MA (Fenshi MA) Futures Strategy.

This script runs the TimeLine MA strategy using rebar futures data RB889.csv.
The strategy is based on time average price line and moving average filter,
with trailing stop loss.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import os
from pathlib import Path
from typing import Any

import backtrader as bt
import pandas as pd
import yaml
from backtrader.comminfo import ComminfoFuturesPercent

# Import strategy and data feed from strategy_fenshi_ma.py
from strategy_fenshi_ma import RbPandasFeed, TimeLineMaStrategy

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_rb889_data(filename: str = "RB889.csv") -> pd.DataFrame:
    """Load rebar futures data.

    Keep the original data loading logic.
    """
    df = pd.read_csv(resolve_data_path(filename))
    # Only use these columns from the data
    df = df[['datetime', 'open', 'high', 'low', 'close', 'volume', 'open_interest']]
    df.columns = ['datetime', 'open', 'high', 'low', 'close', 'volume', 'openinterest']
    # Sort and deduplicate
    df = df.sort_values("datetime")
    df = df.drop_duplicates("datetime")
    df.index = pd.to_datetime(df['datetime'])
    df = df[['open', 'high', 'low', 'close', 'volume', 'openinterest']]
    # Remove error data with close price of 0
    df = df.astype("float")
    df = df[(df["open"] > 0) & (df['close'] > 0)]
    # Shorten date range to speed up testing
    df = df[df.index >= '2019-01-01']
    return df


def run():
    """Run the TimeLine MA strategy backtest.

    Run backtest using rebar futures data RB889.csv.
    """
    # Load configuration
    config = load_config()
    params = config.get('params', {})
    data_config = config.get('data', {})
    backtest_config = config.get('backtest', {})

    # Create cerebro
    cerebro = bt.Cerebro(stdstats=True)

    # Load data
    print("Loading rebar futures data...")
    data_filename = data_config.get('symbol', 'RB889') + '.csv'
    df = load_rb889_data(data_filename)
    print(f"Data range: {df.index[0]} to {df.index[-1]}, total {len(df)} bars")

    # Use RbPandasFeed to load data
    name = "RB"
    feed = RbPandasFeed(dataname=df)
    cerebro.adddata(feed, name=name)

    # Set contract trading information
    comm = ComminfoFuturesPercent(
        commission=backtest_config.get('commission', 0.0001),
        margin=backtest_config.get('margin', 0.10),
        mult=backtest_config.get('mult', 10)
    )
    cerebro.broker.addcommissioninfo(comm, name=name)
    cerebro.broker.setcash(backtest_config.get('initial_cash', 1000000.0))

    # Add strategy with parameters from config
    cerebro.addstrategy(TimeLineMaStrategy,



                       ma_period=params.get('ma_period', 200),
                       stop_mult=params.get('stop_mult', 1))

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
    # Assert test results (exact values from original test) - based on data after 2019-01-01
    assert strat.bar_num == 41306, f"Expected bar_num=41306, got {strat.bar_num}"
    assert strat.buy_count == 337, f"Expected buy_count=337, got {strat.buy_count}"
    assert strat.sell_count == 240, f"Expected sell_count=240, got {strat.sell_count}"
    assert total_trades == 577, f"Expected total_trades=577, got {total_trades}"
    # assert sharpe_ratio is None or -20 < sharpe_ratio < 20, f"Expected sharpe_ratio=0.691750545190999, got {sharpe_ratio}"
    assert abs(annual_return - (0.04084785450929118)) < 1e-6, f"Expected annual_return=0.04084785450929118, got {annual_return}"
    assert abs(max_drawdown - 0.17075848708181077) < 1e-6, f"Expected max_drawdown=0.17075848708181077, got {max_drawdown}"
    assert abs(final_value - 1105093.7719086385) < 0.01, f"Expected final_value=1105093.7719086385, got {final_value}"

    print("\nAll tests passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("Time Line MA (TimeLine MA) Intraday Strategy")
    print("=" * 60)
    run()
