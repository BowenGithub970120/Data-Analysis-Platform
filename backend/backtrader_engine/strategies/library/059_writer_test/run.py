#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Writer Output Test Strategy Runner.

This module runs the Writer output test strategy backtest.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
from strategy_writer import WriterTestStrategy, load_config

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def run():
    """Run the Writer output test strategy backtest.

    This function loads configuration, sets up the Cerebro engine,
    runs the backtest, and verifies results against expected values.

    Raises:
        AssertionError: If any of the test assertions fail.
        FileNotFoundError: If the required data file cannot be found.
    """
    # Load configuration
    config = load_config()
    initial_cash = config['backtest']['initial_cash']
    params = config.get('params', {})

    cerebro = bt.Cerebro(stdstats=True)
    cerebro.broker.setcash(initial_cash)

    print("Loading data...")
    data_path = resolve_data_path("2005-2006-day-001.txt")
    data = bt.feeds.BacktraderCSVData(
        dataname=str(data_path),
        fromdate=datetime.datetime(2006, 1, 1),
        todate=datetime.datetime(2006, 12, 31)
    )
    cerebro.adddata(data)

    cerebro.addstrategy(WriterTestStrategy, period=params.get('period', 15))



    cerebro.addsizer(bt.sizers.FixedSize, stake=10)

    # Add Writer (no CSV output, only for testing functionality)
    writer_config = config.get('writer', {})
    csv = writer_config.get('csv', False)
    rounding = writer_config.get('rounding', 4)
    cerebro.addwriter(bt.WriterFile, csv=csv, rounding=rounding)

    # Add complete analyzers - use daily timeframe to calculate Sharpe ratio
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe",
                        timeframe=bt.TimeFrame.Days, annualize=True, riskfreerate=0.0)
    cerebro.addanalyzer(bt.analyzers.Returns, _name="returns")
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name="drawdown")
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name="trades")

    add_trade_logger(cerebro)


    # Run backtest and get results
    results = run_and_report(cerebro, prefix="", rnorm_key="rnorm")
    strat = results["strat"]
    sharpe_ratio = results["sharpe_ratio"]
    annual_return = results["annual_return"]
    max_drawdown = results["max_drawdown"]
    total_trades = results["total_trades"]
    final_value = results["final_value"]
    # Assert test results
    assert strat.bar_num == 240, f"Expected bar_num=240, got {strat.bar_num}"
    assert abs(final_value - 102841.00) < 0.01, f"Expected final_value=102841.00, got {final_value}"
    assert abs(sharpe_ratio - 0.8252115748419219) < 1e-6, f"Expected sharpe_ratio=0.8252115748419219, got {sharpe_ratio}"
    assert abs(annual_return - 0.0280711170741429) < 1e-6, f"Expected annual_return=0.0280711170741429, got {annual_return}"
    assert abs(max_drawdown - 2.615813541154893) < 1e-6, f"Expected max_drawdown=2.615813541154893, got {max_drawdown}"
    assert total_trades == 12, f"Expected total_trades=12, got {total_trades}"

    print("\nTest passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("Writer Output Test Strategy")
    print("=" * 60)
    run()
