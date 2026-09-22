#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run module for Data Resample Strategy.

This module runs the data resampling backtest using the configuration
from config.yaml and the SimpleMAStrategy from strategy_data_resample.py.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import os
from pathlib import Path

import backtrader as bt
import yaml
from strategy_data_resample import SimpleMAStrategy

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_backtrader_data(filename):
    """Load Backtrader CSV data.

    Args:
        filename: The data file name.

    Returns:
        bt.feeds.BacktraderCSVData: Backtrader data feed.
    """
    data_path = resolve_data_path(filename)
    return bt.feeds.BacktraderCSVData(dataname=str(data_path))


def run():
    """Run the data resampling backtest.

    This function:
    1. Loads configuration from config.yaml
    2. Creates and configures a Cerebro engine
    3. Loads daily price data
    4. Resamples data to weekly timeframe
    5. Runs the SimpleMAStrategy with multiple analyzers
    6. Validates results against expected values

    Returns:
        dict: Backtest results including all metrics.
    """
    # Load configuration
    config = load_config()
    strategy_params = config.get('params', {})
    backtest_config = config.get('backtest', {})

    # Create Cerebro engine
    cerebro = bt.Cerebro(stdstats=True)
    initial_cash = backtest_config.get('initial_cash', 100000.0)
    cerebro.broker.setcash(initial_cash)

    # Load data
    print("Loading data...")
    data = load_backtrader_data("2005-2006-day-001.txt")

    # Resample to weekly timeframe
    cerebro.resampledata(
        data,
        timeframe=bt.TimeFrame.Weeks,
        compression=1
    )

    # Add strategy with parameters from config
    cerebro.addstrategy(SimpleMAStrategy, **strategy_params)




    add_standard_analyzers(cerebro, prefix="", add_total_value=False, sharpe_kwargs={"annualize": True, "riskfreerate": 0.0})

    add_trade_logger(cerebro)

    # Run backtest

    # Run backtest and get results
    results = run_and_report(cerebro, prefix="", rnorm_key="rnorm")
    strat = results["strat"]
    sharpe_ratio = results["sharpe_ratio"]
    annual_return = results["annual_return"]
    max_drawdown = results["max_drawdown"]
    total_trades = results["total_trades"]
    final_value = results["final_value"]
    # Assert test results (matching original test file)
    assert strat.bar_num == 89, f"Expected bar_num=89, got {strat.bar_num}"
    assert abs(final_value - 100765.01) < 0.01, f"Expected final_value=100765.01, got {final_value}"
    assert abs(sharpe_ratio - 1.0787422654055023) < 1e-6, f"Expected sharpe_ratio=1.0787422654055023, got {sharpe_ratio}"
    assert abs(annual_return - 0.003817762345337259) < 1e-6, f"Expected annual_return=0.003817762345337259, got {annual_return}"
    assert abs(max_drawdown - 0.3038892199564355) < 1e-6, f"Expected max_drawdown=0.3038892199564355, got {max_drawdown}"
    assert total_trades == 3, f"Expected total_trades=3, got {total_trades}"

    print("\nTest passed!")

    return {
        'bar_num': strat.bar_num,
        'buy_count': strat.buy_count,
        'sell_count': strat.sell_count,
        'total_trades': total_trades,
        'sharpe_ratio': sharpe_ratio,
        'annual_return': annual_return,
        'max_drawdown': max_drawdown,
        'final_value': final_value,
    }


if __name__ == "__main__":
    print("=" * 60)
    print("Data Resample Backtest")
    print("=" * 60)
    run()
