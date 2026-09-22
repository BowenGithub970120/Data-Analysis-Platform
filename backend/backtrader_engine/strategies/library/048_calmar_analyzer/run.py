#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run module for Calmar Ratio Analyzer Strategy.

This module runs the Calmar ratio analyzer backtest using the configuration
from config.yaml and the CalmarTestStrategy from strategy_calmar.py.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
import yaml
from strategy_calmar import CalmarTestStrategy

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_yahoo_data(filename, from_date, to_date):
    """Load Yahoo Finance CSV data.

    Args:
        filename: The data file name.
        from_date: Start datetime for data loading.
        to_date: End datetime for data loading.

    Returns:
        bt.feeds.YahooFinanceCSVData: Backtrader data feed.
    """
    data_path = resolve_data_path(filename)
    return bt.feeds.YahooFinanceCSVData(
        dataname=str(data_path),
        fromdate=from_date,
        todate=to_date
    )


def run():
    """Run the Calmar ratio analyzer backtest.

    This function:
    1. Loads configuration from config.yaml
    2. Creates and configures a Cerebro engine
    3. Loads Yahoo historical price data
    4. Runs the CalmarTestStrategy with multiple analyzers
    5. Validates results against expected values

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
    data = load_yahoo_data(
        "yhoo-1996-2014.txt",
        datetime.datetime(2005, 1, 1),
        datetime.datetime(2010, 12, 31)
    )
    cerebro.adddata(data)

    # Add strategy with parameters from config
    cerebro.addstrategy(CalmarTestStrategy, **strategy_params)



    cerebro.addsizer(bt.sizers.FixedSize, stake=100)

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
    assert strat.bar_num == 1460, f"Expected bar_num=1460, got {strat.bar_num}"
    assert abs(final_value - 98020.00) < 0.01, f"Expected final_value=98020.00, got {final_value}"
    assert abs(sharpe_ratio - (-0.4689333841227036)) < 1e-6, f"Expected sharpe_ratio=-0.4689333841227036, got {sharpe_ratio}"
    assert abs(annual_return - (-0.0033319591262466032)) < 1e-6, f"Expected annual_return=-0.0033319591262466032, got {annual_return}"
    assert abs(max_drawdown - 3.2398371164458886) < 1e-6, f"Expected max_drawdown=3.2398371164458886, got {max_drawdown}"
    assert total_trades == 16, f"Expected total_trades=16, got {total_trades}"
    assert calmar_ratio is not None, "Calmar ratio should not be None"
    assert abs(calmar_ratio - (-4.713556837089328e-05)) < 1e-6, f"Expected calmar_ratio=-4.713556837089328e-05, got {calmar_ratio}"

    print("\nTest passed!")

    return {
        'bar_num': strat.bar_num,
        'buy_count': strat.buy_count,
        'sell_count': strat.sell_count,
        'total_trades': total_trades,
        'calmar_ratio': calmar_ratio,
        'sharpe_ratio': sharpe_ratio,
        'annual_return': annual_return,
        'max_drawdown': max_drawdown,
        'final_value': final_value,
    }


if __name__ == "__main__":
    print("=" * 60)
    print("Calmar Analyzer Backtest")
    print("=" * 60)
    run()
