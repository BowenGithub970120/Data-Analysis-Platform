#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R-Breaker Intraday Breakout Strategy Runner.

Loads configuration from config.yaml and runs backtest using rebar futures
data RB889.csv.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import os
from pathlib import Path

import backtrader as bt
import pandas as pd
import yaml
from backtrader.comminfo import ComminfoFuturesPercent

# Import strategy and data feed from local strategy module
from strategy_r_breaker import RbPandasFeed, RBreakerStrategy

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_rb889_data(filename: str = "RB889.csv", max_rows: int = 50000) -> pd.DataFrame:
    """Load rebar futures data.

    Maintains the original data loading logic and limits data rows for faster testing.

    Args:
        filename: Name of the CSV file to load.
        max_rows: Maximum number of rows to load from the data.

    Returns:
        DataFrame containing the loaded and processed futures data.
    """
    df = pd.read_csv(resolve_data_path(filename))
    # Only keep specific columns from the data
    df = df[['datetime', 'open', 'high', 'low', 'close', 'volume', 'open_interest']]
    df.columns = ['datetime', 'open', 'high', 'low', 'close', 'volume', 'openinterest']
    # Sort and remove duplicates
    df = df.sort_values("datetime")
    df = df.drop_duplicates("datetime")
    df.index = pd.to_datetime(df['datetime'])
    df = df[['open', 'high', 'low', 'close', 'volume', 'openinterest']]
    # Limit data rows for faster testing
    if max_rows and len(df) > max_rows:
        df = df.iloc[-max_rows:]
    return df


def run():
    """Run the R-Breaker intraday breakout strategy backtest.

    Performs backtesting using rebar futures data RB889.csv.
    """
    # Load configuration
    config = load_config()
    backtest_config = config['backtest']

    # Create cerebro
    cerebro = bt.Cerebro(stdstats=True)

    # Load data
    print("Loading rebar futures data...")
    df = load_rb889_data("RB889.csv")
    print(f"Data range: {df.index[0]} to {df.index[-1]}, total {len(df)} records")

    # Load data using RbPandasFeed
    name = "RB"
    feed = RbPandasFeed(dataname=df)
    cerebro.adddata(feed, name=name)

    # Set contract trading information
    comm = ComminfoFuturesPercent(
        commission=backtest_config['commission'],
        margin=backtest_config['margin'],
        mult=backtest_config['multiplier']
    )
    cerebro.broker.addcommissioninfo(comm, name=name)
    cerebro.broker.setcash(backtest_config['initial_cash'])

    # Add strategy
    cerebro.addstrategy(RBreakerStrategy)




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
    # Assert test results (exact values)
    assert strat.bar_num == 50000, f"Expected bar_num=50000, got {strat.bar_num}"
    assert strat.buy_count == 437, f"Expected buy_count=437, got {strat.buy_count}"
    assert strat.sell_count == 396, f"Expected sell_count=396, got {strat.sell_count}"
    assert total_trades == 667, f"Expected total_trades=667, got {total_trades}"
    assert abs(sharpe_ratio - (-1.9029317932144931)) < 1e-6, f"Expected sharpe_ratio=-1.9029317932144931, got {sharpe_ratio}"
    assert abs(annual_return - (-0.21595324795115386)) < 1e-6, f"Expected annual_return=-0.21595324795115386, got {annual_return}"
    assert abs(max_drawdown - 0.5703196091543717) < 1e-6, f"Expected max_drawdown=0.5703196091543717, got {max_drawdown}"
    assert abs(final_value - 24145.40199999989) < 0.01, f"Expected final_value=24145.40, got {final_value}"

    print("\nAll tests passed!")
    return final_value


if __name__ == "__main__":
    print("=" * 60)
    print("R-Breaker Intraday Breakout Strategy Test")
    print("=" * 60)
    run()
