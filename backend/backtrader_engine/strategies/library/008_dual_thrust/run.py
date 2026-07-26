#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Dual Thrust Intraday Breakout Strategy Runner.

Loads configuration from config.yaml and runs backtest using glass futures
data FG889.csv.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
import pandas as pd
import yaml
from backtrader.comminfo import ComminfoFuturesFixed

# Import strategy and data feed from local strategy module
from strategy_dual_thrust import DualThrustStrategy, FgPandasFeed

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_fg_data(filename: str = "FG889.csv", max_rows: int = None) -> pd.DataFrame:
    """Load glass futures data from CSV file.

    Maintains the original data loading logic with date range filtering.

    Args:
        filename: Name of the CSV file to load.
        max_rows: Maximum number of rows to load for faster testing.

    Returns:
        DataFrame containing the loaded futures data with filtered date range.
    """
    data_kwargs = dict(
        fromdate=datetime.datetime(2020, 1, 1),  # Further shorten date range to accelerate testing
        todate=datetime.datetime(2021, 7, 31),
    )

    df = pd.read_csv(resolve_data_path(filename))
    # Only keep these columns from the data
    df = df[['datetime', 'open', 'high', 'low', 'close', 'volume', 'open_interest']]
    df.columns = ['datetime', 'open', 'high', 'low', 'close', 'volume', 'openinterest']
    # Rename columns
    df.index = pd.to_datetime(df['datetime'])
    df = df[['open', 'high', 'low', 'close', 'volume', 'openinterest']]
    df = df[(df.index <= data_kwargs['todate']) & (df.index >= data_kwargs['fromdate'])]
    return df


def run():
    """Run the Dual Thrust intraday breakout strategy backtest.

    Performs backtesting using glass futures data from FG889.csv file.

    Raises:
        AssertionError: If test assertions fail.
    """
    # Load configuration
    config = load_config()
    backtest_config = config['backtest']

    # Create cerebro
    cerebro = bt.Cerebro(stdstats=True)

    # Load data
    print("Loading glass futures data...")
    df = load_fg_data("FG889.csv")
    print(f"Data range: {df.index[0]} to {df.index[-1]}, total {len(df)} bars")

    # Load data using FgPandasFeed
    name = "FG"
    feed = FgPandasFeed(dataname=df)
    cerebro.adddata(feed, name=name)

    # Set contract trading information (using fixed commission)
    comm = ComminfoFuturesFixed(
        commission=backtest_config['commission'],
        margin=backtest_config['margin'],
        mult=backtest_config['multiplier']
    )
    cerebro.broker.addcommissioninfo(comm, name=name)
    cerebro.broker.setcash(backtest_config['initial_cash'])

    # Add strategy
    cerebro.addstrategy(DualThrustStrategy)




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
    # Assert test results (exact values) - Based on data from 2020-01-01 to 2021-07-31
    assert strat.bar_num == 123960, f"Expected bar_num=123960, got {strat.bar_num}"
    assert strat.buy_count == 14, f"Expected buy_count=14, got {strat.buy_count}"
    assert strat.sell_count == 7, f"Expected sell_count=7, got {strat.sell_count}"
    assert total_trades == 21, f"Expected total_trades=21, got {total_trades}"
    # final_value tolerance: 0.01, other indicators tolerance: 1e-6
    assert abs(sharpe_ratio - (-16.73034120003273)) < 1e-6, f"Expected sharpe_ratio=-16.73034120003273, got {sharpe_ratio}"
    assert abs(annual_return - (-0.016015877679295135)) < 1e-6, f"Expected annual_return=-0.016015877679295135, got {annual_return}"
    assert abs(max_drawdown - 0.04545908283255804) < 1e-6, f"Expected max_drawdown=0.04545908283255804, got {max_drawdown}"
    assert abs(final_value - 48788.0) < 0.01, f"Expected final_value=48788.0, got {final_value}"

    print("\nAll tests passed!")
    return final_value


if __name__ == "__main__":
    print("=" * 60)
    print("Dual Thrust Intraday Breakout Strategy Test")
    print("=" * 60)
    run()
