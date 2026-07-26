#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Run script for MultiTrades Strategy.

This script runs the MultiTrades Strategy backtest with data loading
and validates results against expected values.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
from strategy_multitrades import MultiTradesStrategy, load_config

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def run():
    """Run the MultiTrades Strategy backtest.

    Loads configuration from config.yaml, sets up the cerebro engine,
    loads historical data, runs the backtest with multi-trade mode, and validates results.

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
    cerebro.broker.setcash(backtest_config.get('initial_cash', 100000.0))

    print("Loading data...")
    # Load historical price data
    data_file = data_config.get('symbol', '2005-2006-day-001') + ".txt"
    data_path = resolve_data_path(data_file)
    data = bt.feeds.BacktraderCSVData(
        dataname=str(data_path),
        fromdate=datetime.datetime(2006, 1, 1),
        todate=datetime.datetime(2006, 12, 31)
    )
    cerebro.adddata(data, name="DATA")

    # Add strategy with multi-trade mode enabled
    cerebro.addstrategy(MultiTradesStrategy, **params)




    # Add performance analyzers
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="my_sharpe")
    cerebro.addanalyzer(bt.analyzers.Returns, _name="my_returns")
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name="my_drawdown")
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name="my_trade")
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
    assert strat.bar_num == 240, f"Expected bar_num=240, got {strat.bar_num}"
    assert abs(final_value - 100916.1) < 0.01, f"Expected final_value=100916.10, got {final_value}"
    assert sharpe_ratio is None, f"Expected sharpe_ratio=None, got {sharpe_ratio}"
    assert abs(annual_return - (0.009052737167560457)) < 1e-6, f"Expected annual_return=0.009052737167560457, got {annual_return}"
    assert abs(max_drawdown - 3.195383835382446) < 1e-6, f"Expected max_drawdown=3.195383835382446, got {max_drawdown}"

    print("\nTest passed!")
    return final_value


if __name__ == "__main__":
    print("=" * 60)
    print("MultiTrades Strategy Backtest")
    print("=" * 60)
    run()
