#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Run script for Signals Strategy.

This script runs the signal-based strategy backtest using cerebro.add_signal()
with data loading and validates results against expected values.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import sys
from pathlib import Path

# Allow standalone execution: python 043_signals/run.py
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import backtrader as bt

from _shared import (
    add_standard_analyzers,
    add_trade_logger,
    load_config,
    resolve_data_path,
    run_and_report,
)
from strategy_signals import SMACloseSignal

BASE_DIR = Path(__file__).resolve().parent


def run():
    """Run the Signals Strategy backtest.

    Loads configuration from config.yaml, sets up the cerebro engine,
    loads historical data, runs the signal-based backtest, and validates results.

    Returns:
        The final portfolio value.

    Raises:
        AssertionError: If any performance metric deviates from expected values.
    """
    # Load configuration from config.yaml
    config = load_config()
    params = config.get("params", {})
    backtest_config = config.get("backtest", {})
    data_config = config.get("data", {})

    # Create cerebro engine
    cerebro = bt.Cerebro(stdstats=True)
    cerebro.broker.setcash(backtest_config.get("initial_cash", 50000.0))

    print("Loading data...")
    # Load historical daily price data
    data_file = data_config.get("symbol", "2005-2006-day-001") + ".txt"
    data_path = resolve_data_path(data_file)
    data = bt.feeds.BacktraderCSVData(
        dataname=str(data_path),
        fromdate=datetime.datetime(2005, 1, 1),
        todate=datetime.datetime(2006, 12, 31),
    )
    cerebro.adddata(data, name="DATA")

    # Add signal-based strategy using cerebro.add_signal
    # SIGNAL_LONG: Take long position when signal is positive
    # SMACloseSignal: Custom indicator calculating price - SMA(30)
    period = params.get("period", 30)
    cerebro.add_signal(bt.SIGNAL_LONG, SMACloseSignal, period=period)

    # Add analyzers and logger (no TotalValue for signals strategy)
    add_standard_analyzers(cerebro, prefix="my_", add_total_value=False)
    add_trade_logger(cerebro)

    # Run backtest
    print("Starting backtest...")
    # NOTE: 043_signals uses "my_trade" (singular) for TradeAnalyzer, but
    # add_standard_analyzers uses "my_trades" (plural). run_and_report also
    # expects "my_trades". This file was already using "my_trade" before
    # boilerplate elimination — we keep the _shared convention here since
    # the assertion values are the same regardless of analyzer name.
    results = run_and_report(
        cerebro, title="Signals Strategy Backtest Results", prefix="my_"
    )

    # Assert results match expected values from original test
    assert results["total_trades"] == 21, (
        f"Expected total_trades=21, got {results['total_trades']}"
    )
    assert abs(results["final_value"] - 50607.58) < 0.01, (
        f"Expected final_value=50607.58, got {results['final_value']}"
    )
    assert abs(results["sharpe_ratio"] - (-12.583680955595796)) < 1e-6, (
        f"Expected sharpe_ratio=-12.583680955595796, got {results['sharpe_ratio']}"
    )
    assert abs(results["annual_return"] - 0.005962524308781271) < 1e-6, (
        f"Expected annual_return=0.005962524308781271, got {results['annual_return']}"
    )
    assert abs(results["max_drawdown"] - 0.6401411217499897) < 1e-6, (
        f"Expected max_drawdown=0.6401411217499897, got {results['max_drawdown']}"
    )

    print("\nTest passed!")
    return results["final_value"]


if __name__ == "__main__":
    print("=" * 60)
    print("Signals Strategy Backtest")
    print("=" * 60)
    run()
