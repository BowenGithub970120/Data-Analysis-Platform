#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""PSAR Parabolic SAR Indicator Strategy Runner.

This module runs the PSAR Parabolic SAR strategy backtest.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import os
from pathlib import Path

import backtrader as bt
from strategy_psar import PSARStrategy, load_config

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def run():
    """Run the PSAR Parabolic SAR strategy backtest.

    This function loads configuration, sets up the Cerebro engine,
    runs the backtest, and verifies results against expected values.

    Raises:
        AssertionError: If any of the test assertions fail.
        FileNotFoundError: If the required data file cannot be found.
    """
    # Load configuration
    config = load_config()
    initial_cash = config['backtest']['initial_cash']

    cerebro = bt.Cerebro(stdstats=True)
    cerebro.broker.setcash(initial_cash)

    print("Loading data...")
    data_path = resolve_data_path("2005-2006-day-001.txt")
    data = bt.feeds.BacktraderCSVData(dataname=str(data_path))
    cerebro.adddata(data)

    cerebro.addstrategy(PSARStrategy)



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
    assert strat.bar_num == 511, f"Expected bar_num=511, got {strat.bar_num}"
    assert abs(final_value - 105435.8) < 0.01, f"Expected final_value=105435.80, got {final_value}"
    assert abs(sharpe_ratio - (2.423395072162198)) < 1e-6, f"Expected sharpe_ratio=2.423395072162198, got {sharpe_ratio}"
    assert abs(annual_return - (0.026394826422567123)) < 1e-6, f"Expected annual_return=0.026394826422567123, got {annual_return}"
    assert abs(max_drawdown - 3.0649081759956647) < 1e-6, f"Expected max_drawdown=3.0649081759956647, got {max_drawdown}"

    print("\nTest passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("PSAR Parabolic SAR Indicator Strategy")
    print("=" * 60)
    run()
