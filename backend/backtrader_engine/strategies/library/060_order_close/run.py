#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run script for Order Close Strategy.

This script runs the Order Close strategy which executes orders at closing price.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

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
    """Load data for the strategy.

    Args:
        symbol: Data file name or symbol

    Returns:
        Backtrader data feed
    """
    data_path = resolve_data_path(f"{symbol}.txt")
    return bt.feeds.BacktraderCSVData(dataname=str(data_path))


def run():
    """Run the Order Close strategy backtest.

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

    cerebro = bt.Cerebro(stdstats=True)
    cerebro.broker.setcash(backtest_config.get('initial_cash', 100000.0))
    cerebro.broker.seteosbar(True)  # End of session bar

    print("Loading data...")
    symbol = data_config.get('symbol', '2005-2006-day-001')
    data = load_data(symbol)
    cerebro.adddata(data)

    cerebro.addstrategy(OrderCloseStrategy, period=strategy_params.get('period', 15))



    cerebro.addsizer(bt.sizers.FixedSize, stake=10)
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe")
    cerebro.addanalyzer(bt.analyzers.Returns, _name="returns")
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name="drawdown")
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
    add_trade_logger(cerebro)


    # Run backtest and get results
    results = run_and_report(cerebro, prefix="", rnorm_key="rnorm")
    strat = results["strat"]
    sharpe_ratio = results["sharpe_ratio"]
    annual_return = results["annual_return"]
    max_drawdown = results["max_drawdown"]
    final_value = results["final_value"]
    assert strat.bar_num == 497, f"Expected bar_num=497, got {strat.bar_num}"
    assert abs(final_value - 102995.5) < 0.01, f"Expected final_value=102995.50, got {final_value}"
    assert abs(sharpe_ratio - (0.3210201519350739)) < 1e-6, f"Expected sharpe_ratio=0.3210201519350739, got {sharpe_ratio}"
    assert abs(annual_return - (0.014632998393384895)) < 1e-6, f"Expected annual_return=0.014632998393384895, got {annual_return}"
    assert abs(max_drawdown - 4.113455968673918) < 1e-6, f"Expected max_drawdown=4.113455968673918, got {max_drawdown}"

    print("\nTest passed!")


if __name__ == "__main__":
    # Import the strategy class
    from strategy_order_close import OrderCloseStrategy

    print("=" * 60)
    print("Order Close Strategy")
    print("=" * 60)
    run()
