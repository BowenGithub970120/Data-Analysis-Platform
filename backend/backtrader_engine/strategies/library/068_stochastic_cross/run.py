#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run script for Stochastic Cross Strategy.

This script runs a backtest of the Stochastic crossover strategy which
combines SMA trend indicators with Stochastic oscillator signals.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
import yaml

# Import strategy from strategy module
from strategy_stochastic_cross import StochasticCrossStrategy

# Base directory for data file resolution
BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def run():
    """Run the Stochastic crossover strategy backtest.

    This test function sets up a complete backtest environment using historical
    Oracle Corporation stock data from 2010-2014. It validates the strategy's
    implementation by checking that performance metrics match expected values.

    The test performs the following:
        1. Creates a Cerebro engine instance
        2. Loads historical price data from a CSV file
        3. Configures the StochasticCrossStrategy with default parameters
        4. Sets initial capital and commission structure
        5. Adds performance analyzers (Sharpe Ratio, Returns, Drawdown, Trades)
        6. Runs the backtest over the specified date range
        7. Validates results against expected values

    Raises:
        AssertionError: If any of the performance metrics do not match the
            expected values within tolerance.
        FileNotFoundError: If the Oracle data file cannot be located.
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
        fromdate=datetime.datetime(2010, 1, 1),
        todate=datetime.datetime(2014, 12, 31),
    )

    cerebro.adddata(data)
    cerebro.addstrategy(StochasticCrossStrategy)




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
    assert strat.bar_num == 1228, f"Expected bar_num=1228, got {strat.bar_num}"
    assert abs(final_value - 100183.85) < 0.01, f"Expected final_value=100183.85, got {final_value}"
    assert abs(sharpe_ratio - (0.8140783317581928)) < 1e-6, f"Expected sharpe_ratio=0.0, got {sharpe_ratio}"
    assert abs(annual_return - (0.00036830689381886077)) < 1e-6, f"Expected annual_return=0.0, got {annual_return}"
    assert abs(max_drawdown - 0.07746163959163185) < 1e-6, f"Expected max_drawdown=0.0, got {max_drawdown}"

    print("\nTest passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("Stochastic Cross Strategy Test")
    print("=" * 60)
    run()
