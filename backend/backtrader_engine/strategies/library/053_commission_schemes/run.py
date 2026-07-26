#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run module for Commission Schemes Strategy.

This module runs the commission schemes backtest using the configuration
from config.yaml and the CommissionStrategy from strategy_commission.py.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import os
from pathlib import Path

import backtrader as bt
import yaml
from strategy_commission import CommissionStrategy, setup_commission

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
    """Run the commission schemes backtest.

    This function:
    1. Loads configuration from config.yaml
    2. Creates and configures a Cerebro engine
    3. Loads historical price data
    4. Sets up commission scheme from config
    5. Runs the CommissionStrategy with multiple analyzers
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
    cerebro.adddata(data)

    # Add strategy with parameters from config
    cerebro.addstrategy(CommissionStrategy, **strategy_params)




    # Setup commission from config
    setup_commission(cerebro, config)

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
    assert strat.bar_num == 482, f"Expected bar_num=482, got {strat.bar_num}"
    assert abs(final_value - 104365.90) < 0.01, f"Expected final_value=104365.90, got {final_value}"
    assert abs(sharpe_ratio - 0.6357284100176122) < 1e-6, f"Expected sharpe_ratio=0.6357284100176122, got {sharpe_ratio}"
    assert abs(annual_return - 0.021255309375668045) < 1e-6, f"Expected annual_return=0.021255309375668045, got {annual_return}"
    assert abs(max_drawdown - 3.584955980213795) < 1e-6, f"Expected max_drawdown=3.584955980213795, got {max_drawdown}"
    assert total_trades == 9, f"Expected total_trades=9, got {total_trades}"
    assert abs(strat.total_commission - 600.90) < 0.01, f"Expected total_commission=600.90, got {strat.total_commission}"

    print("\nTest passed!")

    return {
        'bar_num': strat.bar_num,
        'buy_count': strat.buy_count,
        'sell_count': strat.sell_count,
        'total_trades': total_trades,
        'sharpe_ratio': sharpe_ratio,
        'annual_return': annual_return,
        'max_drawdown': max_drawdown,
        'total_commission': strat.total_commission,
        'final_value': final_value,
    }


if __name__ == "__main__":
    print("=" * 60)
    print("Commission Schemes Backtest")
    print("=" * 60)
    run()
