#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run script for Percent Rank Strategy.

This script runs a backtest for the Percent Rank strategy and validates
the results against expected performance metrics.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
from strategy_percent_rank import PercentRankStrategy, load_config

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def run():
    """Run the Percent Rank strategy backtest.

    This function:
    1. Loads configuration from config.yaml
    2. Creates and configures a Cerebro backtest engine
    3. Loads historical data
    4. Runs the backtest
    5. Validates results against expected values

    Raises:
        AssertionError: If any metric does not match expected values
    """
    # Load configuration
    config = load_config()
    backtest_config = config.get('backtest', {})

    # Create cerebro
    cerebro = bt.Cerebro()

    # Load data
    data_path = resolve_data_path("orcl-1995-2014.txt")
    data = bt.feeds.GenericCSVData(
        dataname=str(data_path),
        dtformat='%Y-%m-%d',
        datetime=0, open=1, high=2, low=3, close=4, volume=5, openinterest=-1,
        fromdate=datetime.datetime(2000, 1, 1),
        todate=datetime.datetime(2014, 12, 31),
    )
    cerebro.adddata(data)

    # Add strategy with parameters from config
    params = config.get('params', {})
    cerebro.addstrategy(PercentRankStrategy, **params)




    # Set broker settings from config
    cerebro.broker.setcash(backtest_config.get('initial_cash', 100000))
    cerebro.broker.setcommission(commission=backtest_config.get('commission', 0.001))

    add_standard_analyzers(cerebro, prefix="", add_total_value=False)
    add_trade_logger(cerebro)

    # Run backtest

    # Run backtest and get results
    results = run_and_report(cerebro, prefix="", rnorm_key="rnorm")
    strat = results["strat"]
    sharpe_ratio = results["sharpe_ratio"]
    annual_return = results["annual_return"]
    max_drawdown = results["max_drawdown"]
    final_value = results["final_value"]
    assert strat.bar_num == 3548, f"Expected bar_num=3548, got {strat.bar_num}"
    assert abs(final_value - 100302.26) < 0.01, f"Expected final_value=100302.26, got {final_value}"
    assert abs(sharpe_ratio - (0.8675517538455737)) < 1e-6, f"Expected sharpe_ratio=0.8675517538455737, got {sharpe_ratio}"
    assert abs(annual_return - (0.00020164856372564902)) < 1e-6, f"Expected annual_return=0.00020164856372564902, got {annual_return}"
    assert abs(max_drawdown - 0.11557448332367173) < 1e-6, f"Expected max_drawdown=0.11557448332367173, got {max_drawdown}"

    print("\nTest passed!")


if __name__ == "__main__":
    run()
