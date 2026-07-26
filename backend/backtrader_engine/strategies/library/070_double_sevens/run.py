#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run script for Double Sevens Strategy.

This script runs Larry Connor's Double Sevens strategy backtest.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
import yaml

# Import strategy from strategy module
from strategy_double_sevens import DoubleSevensStrategy

# Base directory for data file resolution
BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def run():
    """Run the Double Sevens strategy backtest.

    This test function:
    1. Loads historical price data for Oracle (ORCL) from 2005-2014
    2. Runs the Double Sevens trading strategy with default parameters
    3. Validates strategy performance metrics including Sharpe ratio,
       annual returns, maximum drawdown, and final portfolio value

    The test uses Oracle stock data from 2005-2014 with starting capital of
    $100,000 and a 0.1% commission rate. Expected values are based on the
    deterministic behavior of the strategy implementation.

    Raises:
        AssertionError: If any of the performance metrics do not match expected
            values within specified tolerances (1e-6 for most metrics, 0.01 for
            final portfolio value).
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
        fromdate=datetime.datetime(2005, 1, 1),
        todate=datetime.datetime(2014, 12, 31),
    )

    cerebro.adddata(data)
    cerebro.addstrategy(DoubleSevensStrategy)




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
    assert strat.bar_num == 2317, f"Expected bar_num=2317, got {strat.bar_num}"
    assert abs(final_value - 100090.36) < 0.01, f"Expected final_value=100090.36, got {final_value}"
    assert abs(sharpe_ratio - (0.19450685966492476)) < 1e-6, f"Expected sharpe_ratio=0.0, got {sharpe_ratio}"
    assert abs(annual_return - (9.047151710597933e-05)) < 1e-6, f"Expected annual_return=0.0, got {annual_return}"
    assert abs(max_drawdown - 0.1424209289556953) < 1e-6, f"Expected max_drawdown=0.0, got {max_drawdown}"

    print("\nTest passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("Double Sevens Strategy Test")
    print("=" * 60)
    run()
