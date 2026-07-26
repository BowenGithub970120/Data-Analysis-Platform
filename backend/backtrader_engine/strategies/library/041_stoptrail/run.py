#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Run script for StopTrail Trailing Stop Strategy

This script runs the StopTrail Strategy backtest with configuration
loaded from config.yaml and validates results against expected values.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
from strategy_stoptrail import StopTrailStrategy, load_config



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def run():
    """Run the StopTrail Strategy backtest.

    This function:
    1. Loads configuration from config.yaml
    2. Creates and configures a Cerebro backtesting engine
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

    # Create Cerebro engine
    cerebro = bt.Cerebro(stdstats=True)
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

    # Add strategy
    cerebro.addstrategy(StopTrailStrategy)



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
    # Tolerance for final_value: 0.01, tolerance for other metrics: 1e-6
    assert strat.bar_num == 492, f"Expected bar_num=492, got {strat.bar_num}"
    assert strat.buy_count == 12, f"Expected buy_count=12, got {strat.buy_count}"
    assert strat.sell_count == 11, f"Expected sell_count=11, got {strat.sell_count}"
    assert total_trades == 12, f"Expected total_trades=12, got {total_trades}"
    assert abs(sharpe_ratio - 1.1907318477311835) < 1e-6, f"Expected sharpe_ratio=1.1907318477311835, got {sharpe_ratio}"
    assert abs(annual_return - 0.02521785636583261) < 1e-6, f"Expected annual_return=0.02521785636583261, got {annual_return}"
    assert abs(max_drawdown - 3.2630429367196996) < 1e-6, f"Expected max_drawdown=3.2630429367196996, got {max_drawdown}"
    assert abs(final_value - 105190.30) < 0.01, f"Expected final_value=105190.30, got {final_value}"

    print("\nTest passed!")


if __name__ == "__main__":
    run()
