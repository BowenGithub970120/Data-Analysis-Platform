#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SMA Cross Signal moving average crossover strategy runner.

This module provides a run() function to execute the SMA Cross Signal strategy backtest.
It loads configuration from config.yaml, data from strategy_sma_cross_signal module,
and runs the backtest with the same assertions as the original test file.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
import yaml

# Import strategy class
from strategy_sma_cross_signal import SmaCrossSignalStrategy

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_backtrader_data():
    """Load Backtrader CSV data for backtesting.

    Returns:
        bt.feeds.BacktraderCSVData: Data feed for backtrader.
    """
    print("Loading data...")
    data_path = resolve_data_path("2005-2006-day-001.txt")
    data = bt.feeds.BacktraderCSVData(
        dataname=str(data_path),
        fromdate=datetime.datetime(2005, 1, 1),
        todate=datetime.datetime(2006, 12, 31)
    )
    return data


def run():
    """Run the SMA Cross Signal strategy backtest.

    This function creates a cerebro instance, loads Backtrader CSV data,
    runs the backtesting with SmaCrossSignalStrategy, and verifies results using
    assertions matching the original test file.

    Returns:
        Backtest results.
    """
    # Load configuration
    config = load_config()

    # Create cerebro
    cerebro = bt.Cerebro(stdstats=True)
    cerebro.broker.setcash(config['backtest']['initial_cash'])

    # Load data
    data = load_backtrader_data()
    cerebro.adddata(data, name="DATA")

    # Add strategy with parameters from config
    params = config.get('params', {})
    cerebro.addstrategy(SmaCrossSignalStrategy, **params)



    cerebro.addsizer(bt.sizers.FixedSize, stake=10)

    add_standard_analyzers(cerebro, prefix="my_", add_total_value=True)

    add_trade_logger(cerebro)


    # Run backtest and get results
    results = run_and_report(cerebro, prefix="my_", rnorm_key="rnorm")
    strat = results["strat"]
    sharpe_ratio = results["sharpe_ratio"]
    annual_return = results["annual_return"]
    max_drawdown = results["max_drawdown"]
    total_trades = results["total_trades"]
    final_value = results["final_value"]
    # Assertions (matching original test file)
    assert strat.bar_num == 492, f"Expected bar_num=492, got {strat.bar_num}"
    assert strat.buy_count == 14, f"Expected buy_count=14, got {strat.buy_count}"
    assert strat.sell_count == 13, f"Expected sell_count=13, got {strat.sell_count}"
    assert strat.win_count == 6, f"Expected win_count=6, got {strat.win_count}"
    assert strat.loss_count == 7, f"Expected loss_count=7, got {strat.loss_count}"
    assert total_trades == 14, f"Expected total_trades=14, got {total_trades}"
    # final_value tolerance: 0.01, other metrics tolerance: 1e-6
    assert abs(final_value - 105288.6) < 0.01, f"Expected final_value=105288.60, got {final_value}"
    assert abs(sharpe_ratio - (1.6727759789938865)) < 1e-6, f"Expected sharpe_ratio=1.6727759789938865, got {sharpe_ratio}"
    assert abs(annual_return - (0.02568929107574943)) < 1e-6, f"Expected annual_return=0.02568929107574943, got {annual_return}"
    assert abs(max_drawdown - 3.1366613257893725) < 1e-6, f"Expected max_drawdown=3.1366613257893725, got {max_drawdown}"

    print("\nAll tests passed!")
    return results


if __name__ == "__main__":
    print("=" * 60)
    print("SMA Cross Signal moving average crossover strategy run")
    print("=" * 60)
    run()
