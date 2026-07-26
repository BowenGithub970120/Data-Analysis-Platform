#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Aberration (Bollinger Band Breakout) Futures Strategy Runner.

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
from strategy_aberration import AberrationStrategy, RbPandasFeed

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_rb889_data(filename: str = "RB889.csv", max_rows: int = 50000) -> pd.DataFrame:
    """Load rebar futures data.

    Maintains the original data loading logic and limits data rows to speed up testing.

    Args:
        filename: Name of the CSV file to load.
        max_rows: Maximum number of rows to load (default: 50000).

    Returns:
        DataFrame containing the loaded and processed futures data.
    """
    df = pd.read_csv(resolve_data_path(filename))
    # Only keep specific columns from the data
    df = df[['datetime', 'open', 'high', 'low', 'close', 'volume', 'open_interest']]
    df.columns = ['datetime', 'open', 'high', 'low', 'close', 'volume', 'openinterest']
    # Sort and deduplicate
    df = df.sort_values("datetime")
    df = df.drop_duplicates("datetime")
    df.index = pd.to_datetime(df['datetime'])
    df = df[['open', 'high', 'low', 'close', 'volume', 'openinterest']]
    # Remove some error data with closing price of 0
    df = df.astype("float")
    df = df[(df["open"] > 0) & (df['close'] > 0)]
    # Limit data rows to speed up testing
    if max_rows and len(df) > max_rows:
        df = df.iloc[-max_rows:]
    return df


def run():
    """Run the Aberration Bollinger Band breakout strategy backtest.

    Performs backtesting using rebar futures data RB889.csv and validates
    the results against expected values.

    Raises:
        AssertionError: If any of the test assertions fail.
    """
    # Load configuration
    config = load_config()
    backtest_config = config['backtest']
    params_config = config['params']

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

    # Add strategy with fixed parameters boll_period=200, boll_mult=2
    cerebro.addstrategy(AberrationStrategy, boll_period=params_config['boll_period'], boll_mult=params_config['boll_mult'])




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
    assert strat.bar_num == 49801, f"Expected bar_num=49801, got {strat.bar_num}"
    assert strat.buy_count == 244, f"Expected buy_count=244, got {strat.buy_count}"
    assert strat.sell_count == 245, f"Expected sell_count=245, got {strat.sell_count}"
    assert total_trades == 245, f"Expected total_trades=245, got {total_trades}"
    assert abs(sharpe_ratio - (-0.207410495949062)) < 1e-6, f"Expected sharpe_ratio=-0.207410495949062, got {sharpe_ratio}"
    assert abs(annual_return - (-0.005304130671472128)) < 1e-6, f"Expected annual_return=-0.005304130671472128, got {annual_return}"
    assert abs(max_drawdown - 0.27322154569702256) < 1e-6, f"Expected max_drawdown=0.27322154569702256, got {max_drawdown}"
    assert abs(final_value - 984213.4012779507) < 0.01, f"Expected final_value=984213.40, got {final_value}"

    print("\nAll tests passed!")
    return final_value


if __name__ == "__main__":
    print("=" * 60)
    print("Aberration Bollinger Band Breakout Strategy Test")
    print("=" * 60)
    run()
