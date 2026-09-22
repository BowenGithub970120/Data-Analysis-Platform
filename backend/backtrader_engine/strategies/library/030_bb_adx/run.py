#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""BB_ADX Bollinger Bands + ADX mean reversion strategy runner.

This module provides a run() function to execute the BB_ADX strategy backtest.
It loads configuration from config.yaml, data from strategy_bb_adx module,
and runs the backtest with the same assertions as the original test file.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import os
from pathlib import Path

import backtrader as bt
import pandas as pd
import yaml

# Import strategy class
from strategy_bb_adx import BBADXStrategy

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_sh600000_data():
    """Load Shanghai stock data (SH600000) for backtesting.

    Returns:
        bt.feeds.PandasData: Data feed for backtrader.
    """
    print("Loading Shanghai stock data...")
    data_path = resolve_data_path("sh600000.csv")
    df = pd.read_csv(data_path)
    df['datetime'] = pd.to_datetime(df['datetime'])
    df = df.sort_values('datetime')
    df = df.set_index('datetime')
    df = df[(df.index >= '2000-01-01') & (df.index <= '2022-12-31')]
    df = df[df['close'] > 0]

    df = df[['open', 'high', 'low', 'close', 'volume']]

    data_feed = bt.feeds.PandasData(
        dataname=df,
        datetime=None,
        open=0,
        high=1,
        low=2,
        close=3,
        volume=4,
        openinterest=-1,
    )
    return data_feed


def run():
    """Run the BB_ADX strategy backtest.

    This function creates a cerebro instance, loads Shanghai stock data,
    runs the backtesting with BBADXStrategy, and verifies results using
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
    data_feed = load_sh600000_data()
    cerebro.adddata(data_feed, name="SH600000")

    # Add strategy with parameters from config
    params = config.get('params', {})
    cerebro.addstrategy(BBADXStrategy, **params)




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
    # Assertions - ensure strategy runs correctly (matching original test file)
    assert strat.bar_num == 5388, f"Expected bar_num=5388, got {strat.bar_num}"
    assert strat.buy_count == 296, f"Expected buy_count=296, got {strat.buy_count}"
    assert strat.sell_count == 295, f"Expected sell_count=295, got {strat.sell_count}"
    assert strat.win_count == 59, f"Expected win_count=59, got {strat.win_count}"
    assert strat.loss_count == 234, f"Expected loss_count=234, got {strat.loss_count}"
    assert total_trades == 293, f"Expected total_trades=293, got {total_trades}"
    assert abs(final_value - 99971.15) < 0.01, f"Expected final_value=99971.15, got {final_value}"
    assert abs(sharpe_ratio - (-317.95948928473916)) < 1e-6, f"Expected sharpe_ratio=-317.95948928473916, got {sharpe_ratio}"
    assert abs(annual_return - (-1.3426746125718879e-05)) < 1e-9, f"Expected annual_return=-1.3426746125718879e-05, got {annual_return}"
    assert abs(max_drawdown - 0.037680134320528774) < 1e-6, f"Expected max_drawdown=0.037680134320528774, got {max_drawdown}"

    print("\nAll tests passed!")
    return results


if __name__ == "__main__":
    print("=" * 60)
    print("BB_ADX Bollinger Bands + ADX mean reversion strategy run")
    print("=" * 60)
    run()
