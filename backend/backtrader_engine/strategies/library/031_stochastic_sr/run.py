#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Stochastic SR (Stochastic Support/Resistance) strategy runner.

This module provides a run() function to execute the Stochastic SR strategy backtest.
It loads configuration from config.yaml, data from strategy_stochastic_sr module,
and runs the backtest with the same assertions as the original test file.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import os
from pathlib import Path

import backtrader as bt
import pandas as pd
import yaml

# Import strategy class
from strategy_stochastic_sr import StochasticSRStrategy

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_sh600000_data():
    """Load Shanghai Stock Exchange data (SH600000) for backtesting.

    Returns:
        bt.feeds.PandasData: Data feed for backtrader.
    """
    print("Loading Shanghai Stock Exchange data...")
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
    """Run the Stochastic SR strategy backtest.

    This function creates a cerebro instance, loads Shanghai Stock Exchange data,
    runs the backtesting with StochasticSRStrategy, and verifies results using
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
    cerebro.addstrategy(StochasticSRStrategy, **params)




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
    # Assertions - Ensure the strategy runs correctly (matching original test file)
    assert strat.bar_num == 5398, f"Expected bar_num=5398, got {strat.bar_num}"
    assert strat.buy_count == 309, f"Expected buy_count=309, got {strat.buy_count}"
    assert strat.sell_count == 309, f"Expected sell_count=309, got {strat.sell_count}"
    assert strat.win_count == 112, f"Expected win_count=112, got {strat.win_count}"
    assert strat.loss_count == 197, f"Expected loss_count=197, got {strat.loss_count}"
    assert total_trades == 309, f"Expected total_trades=309, got {total_trades}"
    # final_value tolerance: 0.01, other metrics tolerance: 1e-6
    assert abs(final_value - 99989.23) < 0.01, f"Expected final_value=99989.23, got {final_value}"
    assert abs(sharpe_ratio - (-493.17567594903824)) < 1e-6, f"Expected sharpe_ratio=-493.17567594903824, got {sharpe_ratio}"
    assert abs(annual_return - (-5.012334920267567e-06)) < 1e-10, f"Expected annual_return=-5.012334920267567e-06, got {annual_return}"
    assert abs(max_drawdown - 0.02176998911502407) < 1e-6, f"Expected max_drawdown=0.02176998911502407, got {max_drawdown}"

    print("\nAll tests passed!")
    return results


if __name__ == "__main__":
    print("=" * 60)
    print("Stochastic SR Strategy Run")
    print("=" * 60)
    run()
