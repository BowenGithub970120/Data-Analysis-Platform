#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run script for Two Period RSI Strategy.

This script runs Larry Connor's 2-Period RSI strategy backtest.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
import yaml

# Import strategy from strategy module
from strategy_two_period_rsi import TwoPeriodRSIStrategy

# Base directory for data file resolution
BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def run():
    """Run the Two Period RSI strategy backtest.

    This function:
    1. Loads configuration from config.yaml
    2. Loads Oracle stock data from 2000-2014
    3. Runs the Two Period RSI strategy
    4. Prints performance metrics and validates results

    Raises:
        AssertionError: If any of the test assertions fail.
    """
    # Load configuration
    config = load_config()

    cerebro = bt.Cerebro()

    # Load data
    data_path = resolve_data_path("orcl-1995-2014.txt")
    data = bt.feeds.GenericCSVData(
        dataname=str(data_path),
        dtformat='%Y-%m-%d',
        datetime=0,
        open=1,
        high=2,
        low=3,
        close=4,
        volume=5,
        openinterest=-1,
        fromdate=datetime.datetime(2000, 1, 1),
        todate=datetime.datetime(2014, 12, 31),
    )

    cerebro.adddata(data)
    cerebro.addstrategy(TwoPeriodRSIStrategy)




    # Set broker parameters from config
    cerebro.broker.setcash(config['backtest']['initial_cash'])
    cerebro.broker.setcommission(commission=config['backtest']['commission'])

    add_standard_analyzers(cerebro, prefix="", add_total_value=False)

    add_trade_logger(cerebro)


    # Run backtest and get results
    results = run_and_report(cerebro, prefix="", rnorm_key="rnorm")
    strat = results["strat"]
    sharpe_ratio = results["sharpe_ratio"]
    annual_return = results["annual_return"]
    max_drawdown = results["max_drawdown"]
    total_trades = results["total_trades"]
    final_value = results["final_value"]
    # Assertions - Using precise assertions from test file
    # final_value tolerance: 0.01, other metrics tolerance: 1e-6
    assert strat.bar_num == 3573, f"Expected bar_num=3573, got {strat.bar_num}"
    assert abs(final_value - 100061.23) < 0.01, f"Expected final_value=100061.23, got {final_value}"
    assert abs(sharpe_ratio - (0.5519798674941566)) < 1e-6, f"Expected sharpe_ratio=0.0, got {sharpe_ratio}"
    assert abs(annual_return - (4.0897296253360675e-05)) < 1e-6, f"Expected annual_return=0.0, got {annual_return}"
    assert abs(max_drawdown - 0.02139426944243814) < 1e-6, f"Expected max_drawdown=0.0, got {max_drawdown}"

    print("\nTest passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("Two Period RSI Strategy Test")
    print("=" * 60)
    run()
