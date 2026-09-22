#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run script for Triple Cross Moving Average Crossover Strategy.

This script runs the triple moving average crossover strategy backtest.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
import yaml

# Import strategy from strategy module
from strategy_triple_cross import TripleCrossStrategy

# Base directory for data file resolution
BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def run():
    """Run the triple moving average crossover strategy backtest.

    This test performs the following operations:
        1. Loads historical Oracle stock data from 2010-2014
        2. Runs the TripleCrossStrategy with default parameters (5/8/13 MA periods)
        3. Validates performance metrics against expected values

    The test validates:
        - Number of bars processed: 1245
        - Final portfolio value: ~100063.63
        - Sharpe ratio: ~0.361
        - Annual return: ~0.00013
        - Maximum drawdown: ~0.109

    Raises:
        AssertionError: If any of the performance metrics don't match
            expected values within tolerance (0.01 for final_value, 1e-6 for others).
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
    cerebro.addstrategy(TripleCrossStrategy)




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
    assert strat.bar_num == 1245, f"Expected bar_num=1245, got {strat.bar_num}"
    assert abs(final_value - 100063.63) < 0.01, f"Expected final_value=100063.63, got {final_value}"
    assert abs(sharpe_ratio - (0.3608428642726115)) < 1e-6, f"Expected sharpe_ratio=0.0, got {sharpe_ratio}"
    assert abs(annual_return - (0.00012752914318585638)) < 1e-6, f"Expected annual_return=0.0, got {annual_return}"
    assert abs(max_drawdown - 0.10941659904491363) < 1e-6, f"Expected max_drawdown=0.0, got {max_drawdown}"

    print("\nTest passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("Triple Cross Moving Average Crossover Strategy Test")
    print("=" * 60)
    run()
