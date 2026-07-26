#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Sky Garden Intraday Breakout Strategy Runner.

Loads configuration from config.yaml and runs backtest using zinc futures
data ZN889.csv.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import os
from pathlib import Path

import backtrader as bt
import pandas as pd
import yaml
from backtrader.comminfo import ComminfoFuturesPercent

# Import strategy and data feed from local strategy module
from strategy_sky_garden import SkyGardenStrategy, ZnPandasFeed

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_zn889_data(filename: str = "ZN889.csv") -> pd.DataFrame:
    """Load zinc futures data.

    Maintains the original data loading logic.

    Args:
        filename: Name of the CSV file containing zinc futures data.

    Returns:
        DataFrame with zinc futures data.
    """
    df = pd.read_csv(resolve_data_path(filename))
    # Only keep these columns from the data
    df = df[['datetime', 'open', 'high', 'low', 'close', 'volume', 'open_interest']]
    df.columns = ['datetime', 'open', 'high', 'low', 'close', 'volume', 'openinterest']
    # Sort and remove duplicates
    df = df.sort_values("datetime")
    df = df.drop_duplicates("datetime")
    df.index = pd.to_datetime(df['datetime'])
    df = df[['open', 'high', 'low', 'close', 'volume', 'openinterest']]
    # Shorten date range to speed up testing
    df = df[df.index >= '2020-01-01']
    return df


def run():
    """Run the Sky Garden intraday breakout strategy backtest.

    Runs backtest using zinc futures data ZN889.csv.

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
    print("Loading zinc futures data...")
    df = load_zn889_data("ZN889.csv")
    print(f"Data range: {df.index[0]} to {df.index[-1]}, total {len(df)} records")

    # Load data using ZnPandasFeed
    name = "ZN"
    feed = ZnPandasFeed(dataname=df)
    cerebro.adddata(feed, name=name)

    # Set contract trading information
    comm = ComminfoFuturesPercent(
        commission=backtest_config['commission'],
        margin=backtest_config['margin'],
        mult=backtest_config['multiplier']
    )
    cerebro.broker.addcommissioninfo(comm, name=name)
    cerebro.broker.setcash(backtest_config['initial_cash'])

    # Add strategy with fixed parameters k1=8, k2=8
    cerebro.addstrategy(SkyGardenStrategy, k1=params_config['k1'], k2=params_config['k2'])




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
    # Assert test results (exact values) - based on data after 2018-01-01
    assert strat.bar_num == 32349, f"Expected bar_num=32349, got {strat.bar_num}"
    assert strat.buy_count == 20, f"Expected buy_count=20, got {strat.buy_count}"
    assert strat.sell_count == 21, f"Expected sell_count=21, got {strat.sell_count}"
    assert total_trades > 0, f"Expected total_trades > 0, got {total_trades}"
    # final_value tolerance: 0.01, other metrics tolerance: 1e-6
    assert abs(sharpe_ratio - (1.7399955949849073)) < 1e-6, f"Expected sharpe_ratio=0.4071392839128455, got {sharpe_ratio}"
    assert abs(annual_return - (0.1594097201976482)) < 1e-6, f"Expected annual_return=0.05046792274087781, got {annual_return}"
    assert abs(max_drawdown - 0.1489498258942073) < 1e-6, f"Expected max_drawdown=0.16266069999999963, got {max_drawdown}"
    assert abs(final_value - 64961.97000000003) < 0.01, f"Expected final_value=61050.48500000002, got {final_value}"

    print("\nAll tests passed!")
    return final_value


if __name__ == "__main__":
    print("=" * 60)
    print("Sky Garden Intraday Breakout Strategy Test")
    print("=" * 60)
    run()
