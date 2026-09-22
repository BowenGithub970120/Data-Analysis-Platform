#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run script for Timer Strategy.

This script runs the Timer strategy which tests timer functionality
using a dual moving average crossover strategy.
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
    """Load data for the strategy.

    Args:
        symbol: Data file name or symbol

    Returns:
        Backtrader data feed with session time configured
    """
    data_path = resolve_data_path(f"{symbol}.txt")
    return bt.feeds.BacktraderCSVData(
        dataname=str(data_path),
        timeframe=bt.TimeFrame.Days,
        compression=1,
        sessionstart=datetime.time(9, 0),
        sessionend=datetime.time(17, 30),
    )


def run():
    """Run the Timer strategy backtest.

    This function:
    1. Loads configuration from config.yaml
    2. Creates and configures a Cerebro engine
    3. Adds data and strategy with timer enabled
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

    print("Loading data...")
    symbol = data_config.get('symbol', '2005-2006-day-001')
    data = load_data(symbol)
    cerebro.adddata(data)

    # Map string config to bt.timer values
    when_value = strategy_params.get('when', 'SESSION_START')
    if isinstance(when_value, str) and when_value == 'SESSION_START':
        when_value = bt.timer.SESSION_START

    cerebro.addstrategy(



        TimerStrategy,
        timer=strategy_params.get('timer', True),
        when=when_value,
        fast_period=strategy_params.get('fast_period', 10),
        slow_period=strategy_params.get('slow_period', 30)
    )
    cerebro.addsizer(bt.sizers.FixedSize, stake=10)

    # Add complete analyzers - calculate Sharpe ratio using daily timeframe
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe",
                        timeframe=bt.TimeFrame.Days, annualize=True, riskfreerate=0.0)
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
    total_trades = results["total_trades"]
    final_value = results["final_value"]
    # Assert test results
    assert strat.bar_num == 482, f"Expected bar_num=482, got {strat.bar_num}"
    assert strat.timer_count == 512, f"Expected timer_count=512, got {strat.timer_count}"
    assert abs(final_value - 104966.80) < 0.01, f"Expected final_value=104966.80, got {final_value}"
    assert abs(sharpe_ratio - 0.7210685207398165) < 1e-6, f"Expected sharpe_ratio=0.7210685207398165, got {sharpe_ratio}"
    assert abs(annual_return - 0.024145144571516192) < 1e-6, f"Expected annual_return=0.024145144571516192, got {annual_return}"
    assert abs(max_drawdown - 3.430658473286522) < 1e-6, f"Expected max_drawdown=3.430658473286522, got {max_drawdown}"
    assert total_trades == 9, f"Expected total_trades=9, got {total_trades}"

    print("\nAll tests passed!")


if __name__ == "__main__":
    # Import the strategy class
    from strategy_timers import TimerStrategy

    print("=" * 60)
    print("Timer Strategy")
    print("=" * 60)
    run()
