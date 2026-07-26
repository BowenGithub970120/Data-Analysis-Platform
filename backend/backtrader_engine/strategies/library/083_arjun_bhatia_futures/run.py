#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run script for Arjun Bhatia Futures Trading Strategy."""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
from strategy_arjun_bhatia_futures import ArjunBhatiaFuturesStrategy, load_config

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def run():
    """Run the Arjun Bhatia Futures Trading Strategy backtest.

    This test runs a backtest of the Arjun Bhatia strategy on historical data
    and verifies that key performance metrics match expected values.

    The test:
    1. Loads Oracle stock data from 2010-2014
    2. Runs the Arjun Bhatia strategy with default parameters
    3. Calculates performance metrics (Sharpe ratio, returns, drawdown)
    4. Asserts that results match expected values within tolerance

    Raises:
        AssertionError: If any performance metric falls outside expected tolerance.
    """
    # Load configuration with fallback to defaults
    try:
        config = load_config()
        backtest_config = config.get('backtest', {})
    except Exception as e:
        print(f"Warning: Could not load config file: {e}")
        print("Using default configuration values.")
        backtest_config = {}

    cerebro = bt.Cerebro()
    data_path = resolve_data_path("orcl-1995-2014.txt")
    data = bt.feeds.GenericCSVData(
        dataname=str(data_path),
        dtformat='%Y-%m-%d',
        datetime=0, open=1, high=2, low=3, close=4, volume=5, openinterest=-1,
        fromdate=datetime.datetime(2010, 1, 1),
        todate=datetime.datetime(2014, 12, 31),
    )
    cerebro.adddata(data)
    cerebro.addstrategy(ArjunBhatiaFuturesStrategy)



    cerebro.broker.setcash(backtest_config.get('initial_cash', 100000))
    cerebro.broker.setcommission(commission=backtest_config.get('commission', 0.001))
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe', riskfreerate=0.0)
    cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
    add_trade_logger(cerebro)


    # Run backtest and get results
    results = run_and_report(cerebro, prefix="", rnorm_key="rnorm")
    strat = results["strat"]
    sharpe_ratio = results["sharpe_ratio"]
    annual_return = results["annual_return"]
    max_drawdown = results["max_drawdown"]
    final_value = results["final_value"]
    assert strat.bar_num == 1243, f"Expected bar_num=1243, got {strat.bar_num}"
    assert abs(final_value - 100008.3) < 0.01, f"Expected final_value=100008.3, got {final_value}"
    assert abs(sharpe_ratio - (0.03545852568934664)) < 1e-6, f"Expected sharpe_ratio=0.03545852568934664, got {sharpe_ratio}"
    assert abs(annual_return - (1.6643997595262782e-05)) < 1e-6, f"Expected annual_return=1.6643997595262782e-05, got {annual_return}"
    assert abs(max_drawdown - 0.13555290823752497) < 1e-6, f"Expected max_drawdown=0.13555290823752497, got {max_drawdown}"

    print("\nTest passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("Arjun Bhatia Futures Strategy Backtest")
    print("=" * 60)
    run()
