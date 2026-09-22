#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run script for TD Sequential Strategy.

This script runs the TD Sequential strategy which implements
Tom DeMark's TD Sequential indicator.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
import yaml

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_data(symbol: str):
    """Load ORCL stock data for the strategy.

    Args:
        symbol: Stock symbol (e.g., "ORCL")

    Returns:
        Backtrader data feed with date range filter (2010-2014)
    """
    data_path = resolve_data_path("orcl-1995-2014.txt")
    return bt.feeds.GenericCSVData(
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


def run():
    """Run the TD Sequential strategy backtest.

    This function:
    1. Loads configuration from config.yaml
    2. Creates and configures a Cerebro engine
    3. Adds data and strategy
    4. Runs the backtest
    5. Validates results against expected values
    """
    config = load_config()

    # Get strategy parameters from config
    strategy_params = config.get('params', {})
    data_config = config.get('data', {})
    backtest_config = config.get('backtest', {})

    cerebro = bt.Cerebro()

    # Use existing data file
    symbol = data_config.get('symbol', 'ORCL')
    data = load_data(symbol)

    cerebro.adddata(data)
    cerebro.addstrategy(TDSequentialStrategy)



    cerebro.broker.setcash(backtest_config.get('initial_cash', 100000))
    cerebro.broker.setcommission(commission=backtest_config.get('commission', 0.001))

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
    assert strat.bar_num == 1257, f"Expected bar_num=1257, got {strat.bar_num}"
    assert abs(final_value - 100002.91) < 0.01, f"Expected final_value=100002.91, got {final_value}"
    assert abs(sharpe_ratio - (0.022949645759068132)) < 1e-6, f"Expected sharpe_ratio=0.0, got {sharpe_ratio}"
    assert abs(annual_return - (5.826805806698434e-06)) < 1e-6, f"Expected annual_return=0.0, got {annual_return}"
    assert abs(max_drawdown - 0.08176597127582681) < 1e-6, f"Expected max_drawdown=0.0, got {max_drawdown}"

    print("\nTest passed!")


if __name__ == "__main__":
    # Import the strategy class
    from strategy_td_sequential import TDSequentialStrategy

    print("=" * 60)
    print("TD Sequential Strategy")
    print("=" * 60)
    run()
