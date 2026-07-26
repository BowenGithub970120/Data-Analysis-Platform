#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Run script for Cheat On Open Strategy

This script runs the Cheat On Open Strategy backtest with configuration
loaded from config.yaml and validates results against expected values.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
from strategy_cheat_on_open import CheatOnOpenStrategy, load_config



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def run():
    """Run the Cheat On Open Strategy backtest.

    This function:
    1. Loads configuration from config.yaml
    2. Creates and configures a Cerebro backtesting engine with cheat_on_open=True
    3. Loads historical data
    4. Runs the backtest
    5. Validates results against expected values

    Raises:
        AssertionError: If any performance metric doesn't match expected values.
    """
    # Load configuration
    config = load_config()
    params = config.get('params', {})
    backtest_config = config.get('backtest', {})
    data_config = config.get('data', {})

    # Create Cerebro engine with cheat_on_open enabled
    cerebro = bt.Cerebro(stdstats=True, cheat_on_open=True)
    cerebro.broker.setcash(backtest_config.get('initial_cash', 100000.0))

    # Load data
    print("Loading data...")
    data_path = resolve_data_path(data_config.get('symbol', '2005-2006-day-001.txt') + ".txt")
    data = bt.feeds.BacktraderCSVData(
        dataname=str(data_path),
        fromdate=datetime.datetime(2005, 1, 1),
        todate=datetime.datetime(2006, 12, 31)
    )
    cerebro.adddata(data, name="DATA")

    # Add strategy with default parameters
    cerebro.addstrategy(CheatOnOpenStrategy)




    # Set fixed position size (10 shares per trade)
    cerebro.addsizer(bt.sizers.FixedSize, stake=10)

    add_standard_analyzers(cerebro, prefix="my_", add_total_value=False)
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
    # Assert results match expected values
    assert strat.bar_num == 482, f"Expected bar_num=482, got {strat.bar_num}"
    assert abs(final_value - 104966.8) < 0.01, f"Expected final_value=104966.80, got {final_value}"
    assert abs(sharpe_ratio - (11.647332609673429)) < 1e-6, f"Expected sharpe_ratio=11.647, got {sharpe_ratio}"
    assert abs(annual_return - (0.024145144571516192)) < 1e-6, f"Expected annual_return=0.0241, got {annual_return}"
    assert abs(max_drawdown - 3.430658473286522) < 1e-6, f"Expected max_drawdown=3.431, got {max_drawdown}"

    print("\nTest passed!")


if __name__ == "__main__":
    run()
