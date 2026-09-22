#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""MACD ATR Strategy runner.

This module provides a run() function to execute the MACD ATR strategy backtest.
It loads configuration from config.yaml, data from strategy_macd_atr module,
and runs the backtest with the same assertions as the original test file.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
import yaml

# Import strategy class
from strategy_macd_atr import MACDATRStrategy

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_yahoo_data():
    """Load Yahoo Finance CSV data for backtesting.

    Returns:
        bt.feeds.YahooFinanceCSVData: Data feed for backtrader.
    """
    print("Loading data...")
    data_path = resolve_data_path("yhoo-1996-2014.txt")
    data = bt.feeds.YahooFinanceCSVData(
        dataname=str(data_path),
        fromdate=datetime.datetime(2005, 1, 1),
        todate=datetime.datetime(2014, 12, 31)
    )
    return data


def run():
    """Run the MACD ATR strategy backtest.

    This function creates a cerebro instance, loads Yahoo stock data,
    runs the backtesting with MACDATRStrategy, and verifies results using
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
    data = load_yahoo_data()
    cerebro.adddata(data, name="YHOO")

    # Add strategy with parameters from config
    params = config.get('params', {})
    cerebro.addstrategy(MACDATRStrategy, **params)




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
    assert strat.bar_num == 2477, f"Expected bar_num=2477, got {strat.bar_num}"
    assert strat.buy_count == 46, f"Expected buy_count=46, got {strat.buy_count}"
    assert strat.sell_count == 45, f"Expected sell_count=45, got {strat.sell_count}"
    assert strat.win_count == 17, f"Expected win_count=17, got {strat.win_count}"
    assert strat.loss_count == 28, f"Expected loss_count=28, got {strat.loss_count}"
    assert total_trades == 46, f"Expected total_trades=46, got {total_trades}"
    assert abs(final_value - 49993.58) < 0.01, f"Expected final_value=49993.58, got {final_value}"
    assert abs(sharpe_ratio - (-66.34914054216533)) < 1e-6, f"Expected sharpe_ratio=-66.34914054216533, got {sharpe_ratio}"
    assert abs(annual_return - (-1.2861156358361e-05)) < 1e-9, f"Expected annual_return=-1.2861156358361e-05, got {annual_return}"
    assert abs(max_drawdown - 0.07560831095513623) < 1e-6, f"Expected max_drawdown=0.07560831095513623, got {max_drawdown}"

    print("\nAll tests passed!")
    return results


if __name__ == "__main__":
    print("=" * 60)
    print("MACD ATR Strategy Run")
    print("=" * 60)
    run()
