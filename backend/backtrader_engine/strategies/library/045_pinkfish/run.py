#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Run script for Pinkfish Challenge Strategy.

This script runs the Pinkfish Challenge Strategy backtest with data loading
and validates results against expected values.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
from strategy_pinkfish import PinkfishStrategy, load_config

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def run():
    """Run the Pinkfish Challenge Strategy backtest.

    Loads configuration from config.yaml, sets up the cerebro engine,
    loads historical data, runs the backtest, and validates results.

    Returns:
        The final portfolio value.

    Raises:
        AssertionError: If any performance metric deviates from expected values.
    """
    # Load configuration from config.yaml
    config = load_config()
    params = config.get('params', {})
    backtest_config = config.get('backtest', {})
    data_config = config.get('data', {})

    # Create cerebro engine
    cerebro = bt.Cerebro(stdstats=True)
    cerebro.broker.setcash(backtest_config.get('initial_cash', 50000.0))

    print("Loading data...")
    # Load historical price data
    data_file = data_config.get('symbol', 'yhoo-1996-2014') + ".txt"
    data_path = resolve_data_path(data_file)
    data = bt.feeds.YahooFinanceCSVData(
        dataname=str(data_path),
        fromdate=datetime.datetime(2005, 1, 1),
        todate=datetime.datetime(2006, 12, 31)
    )
    cerebro.adddata(data, name="YHOO")

    # Add strategy with parameters from config
    cerebro.addstrategy(PinkfishStrategy, **params)



    cerebro.addsizer(bt.sizers.FixedSize, stake=100)

    add_standard_analyzers(cerebro, prefix="my_", add_total_value=False)
    add_trade_logger(cerebro)


    # Run backtest and get results
    results = run_and_report(cerebro, prefix="my_", rnorm_key="rnorm")
    strat = results["strat"]
    sharpe_ratio = results["sharpe_ratio"]
    annual_return = results["annual_return"]
    max_drawdown = results["max_drawdown"]
    total_trades = results["total_trades"]
    final_value = results["final_value"]
    # Assert results match expected values from original test
    assert strat.bar_num == 484, f"Expected bar_num=484, got {strat.bar_num}"
    assert abs(final_value - 49739.0) < 0.01, f"Expected final_value=49739.00, got {final_value}"
    assert abs(sharpe_ratio - (-2.519733167360895)) < 1e-6, f"Expected sharpe_ratio=-2.519733167360895, got {sharpe_ratio}"
    assert abs(annual_return - (-0.002618603816279576)) < 1e-6, f"Expected annual_return=-0.002618603816279576, got {annual_return}"
    assert abs(max_drawdown - 0.8234965704259053) < 1e-6, f"Expected max_drawdown=0.8234965704259053, got {max_drawdown}"

    print("\nTest passed!")
    return final_value


if __name__ == "__main__":
    print("=" * 60)
    print("Pinkfish Challenge Strategy Backtest")
    print("=" * 60)
    run()
