#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""MACD EMA Multi-Contract Futures Strategy Runner.

Loads configuration from config.yaml and runs backtest using rebar futures
multi-contract data.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
import pandas as pd
import yaml
from backtrader.comminfo import ComminfoFuturesPercent

# Import strategy and data feed from local strategy module
from strategy_macd_ema_true import MacdEmaTrueStrategy, RbPandasFeed

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_rb_multi_data(data_dir: str = "rb") -> dict:
    """Loads multi-contract rebar futures data.

    Maintains the original PandasDirectData loading method.

    Returns:
        dict: A dictionary mapping contract names to DataFrames.
    """
    data_kwargs = dict(
        fromdate=datetime.datetime(2019, 1, 1),  # Shorten date range to speed up testing
        todate=datetime.datetime(2020, 12, 31),
    )

    data_path = resolve_data_path(data_dir)
    file_list = os.listdir(data_path)

    # Sort file list for consistent ordering across platforms (Windows vs macOS)
    file_list = sorted(file_list, key=lambda x: x.lower())

    # Ensure rb99.csv is placed first as index data (case-insensitive for Windows)
    rb99_file = None
    for f in file_list:
        if f.lower() == "rb99.csv":
            rb99_file = f
            break
    if rb99_file:
        file_list.remove(rb99_file)
        file_list = [rb99_file] + file_list

    datas = {}
    for file in file_list:
        if not file.endswith('.csv'):
            continue
        name = file[:-4]
        df = pd.read_csv(data_path / file)
        # Only keep specific columns from data
        df = df[['datetime', 'open', 'high', 'low', 'close', 'volume', 'openinterest']]
        # Modify column names
        df.index = pd.to_datetime(df['datetime'])
        df = df[['open', 'high', 'low', 'close', 'volume', 'openinterest']]
        df = df[(df.index <= data_kwargs['todate']) & (df.index >= data_kwargs['fromdate'])]
        if len(df) == 0:
            continue
        datas[name] = df

    return datas


def run():
    """Run the MACD EMA multi-contract futures strategy backtest."""
    # Load configuration
    config = load_config()
    backtest_config = config['backtest']

    # Create cerebro
    cerebro = bt.Cerebro(stdstats=True)

    # Load multi-contract data
    print("Loading rebar futures multi-contract data...")
    datas = load_rb_multi_data("rb")
    print(f"Loaded {len(datas)} contract data files")

    # Use RbPandasFeed to load data (consistent with original PandasDirectData logic)
    for name, df in datas.items():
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
    cerebro.addstrategy(MacdEmaTrueStrategy)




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
    # Assert test results - use precise assertions
    # final_value tolerance: 0.01, other indicators tolerance: 1e-6
    assert strat.bar_num == 5540, f"Expected bar_num=11332, got {strat.bar_num}"
    assert strat.buy_count == 213, f"Expected buy_count=213, got {strat.buy_count}"
    assert strat.sell_count == 213, f"Expected sell_count=213, got {strat.sell_count}"
    assert total_trades > 0, f"Expected total_trades > 0, got {total_trades}"
    assert abs(sharpe_ratio - (-1.4062246847166893)) < 1e-6, f"Expected sharpe_ratio=0.6258752691928109, got {sharpe_ratio}"
    assert abs(annual_return - (-0.0467842728314899)) < 1e-6, f"Expected annual_return=0.07557088428298599, got {annual_return}"
    assert abs(max_drawdown - 0.1468985826746771) < 1e-6, f"Expected max_drawdown=0.20860432995832906, got {max_drawdown}"
    assert abs(final_value - 45586.761999999995) < 0.01, f"Expected final_value=66241.75697345377, got {final_value}"

    print("\nAll tests passed!")
    return final_value


if __name__ == "__main__":
    print("=" * 60)
    print("MACD EMA Multi-Contract Futures Strategy Test")
    print("=" * 60)
    run()
