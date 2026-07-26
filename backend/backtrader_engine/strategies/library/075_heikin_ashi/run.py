#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run script for Heikin Ashi Strategy.

This script runs a backtest for the Heikin Ashi strategy and validates
the results against expected performance metrics.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
from strategy_heikin_ashi import HeikinAshiStrategy, load_config

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def run():
    """Run the Heikin Ashi strategy backtest.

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
        fromdate=datetime.datetime(2010, 1, 1),
        todate=datetime.datetime(2014, 12, 31),
    )
    cerebro.adddata(data)

    # Add strategy with parameters from config
    params = config.get('params', {})
    cerebro.addstrategy(HeikinAshiStrategy, **params)




    # Set broker settings from config
    cerebro.broker.setcash(backtest_config.get('initial_cash', 100000))
    cerebro.broker.setcommission(commission=backtest_config.get('commission', 0.001))

    add_standard_analyzers(cerebro, prefix="", add_total_value=False)
    # NOTE: TradeLogger is disabled due to incompatibility with HeikinAshi indicator.
    # When TradeLogger is used with HeikinAshi, the strategy's next() method only runs once
    # instead of processing all bars. This appears to be a bug in how the TradeLogger observer
    # interacts with indicators that use _nextforce=True (like HeikinAshi).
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
    assert strat.bar_num == 1227, f"Expected bar_num=1227, got {strat.bar_num}"
    assert strat.buy_count == 23, f"Expected buy_count=23, got {strat.buy_count}"
    assert strat.sell_count == 22, f"Expected sell_count=22, got {strat.sell_count}"
    assert total_trades == 23, f"Expected total_trades=23, got {total_trades}"
    assert abs(sharpe_ratio - 0.5753306804822258) < 1e-6, f"Expected sharpe_ratio=0.5753306804822258, got {sharpe_ratio}"
    assert abs(annual_return - 0.00018249747132121323) < 1e-6, f"Expected annual_return=0.00018249747132121323, got {annual_return}"
    assert abs(max_drawdown - 0.08758136530069777) < 1e-6, f"Expected max_drawdown=0.08758136530069777, got {max_drawdown}"
    assert abs(final_value - 100091.06) < 0.01, f"Expected final_value=100091.06, got {final_value}"

    print("\nTest passed!")


if __name__ == "__main__":
    run()
