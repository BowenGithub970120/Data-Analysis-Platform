#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run script for Pairs Trading Strategy.

This script runs the Pairs Trading strategy which uses OLS transformation
and Z-Score to trade pairs of assets.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import os
from pathlib import Path

import backtrader as bt
import pandas as pd
import yaml

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_pair_data(symbol: str):
    """Load data for a pair of assets (V and MA).

    Args:
        symbol: Symbol pair identifier (e.g., "V-MA")

    Returns:
        tuple: (data_v, data_ma) - Two Backtrader data feeds
    """
    # Load Visa data
    data_path_v = resolve_data_path("V.csv")
    df_v = pd.read_csv(data_path_v, parse_dates=['Date'], index_col='Date')
    df_v = df_v[['Open', 'High', 'Low', 'Close', 'Volume']]
    df_v.columns = ['open', 'high', 'low', 'close', 'volume']

    # Load Mastercard data
    data_path_ma = resolve_data_path("MA.csv")
    df_ma = pd.read_csv(data_path_ma, parse_dates=['Date'], index_col='Date')
    df_ma = df_ma[['Open', 'High', 'Low', 'Close', 'Volume']]
    df_ma.columns = ['open', 'high', 'low', 'close', 'volume']

    # Align date ranges
    common_dates = df_v.index.intersection(df_ma.index)
    df_v = df_v.loc[common_dates]
    df_ma = df_ma.loc[common_dates]

    # Use only partial data for faster testing
    df_v = df_v.iloc[:500]
    df_ma = df_ma.iloc[:500]

    data_v = bt.feeds.PandasData(dataname=df_v, name='V')
    data_ma = bt.feeds.PandasData(dataname=df_ma, name='MA')

    return data_v, data_ma


def run():
    """Run the Pairs Trading strategy backtest.

    This function:
    1. Loads configuration from config.yaml
    2. Creates and configures a Cerebro engine
    3. Adds data feeds for both assets in the pair
    4. Runs the backtest
    5. Validates results against expected values
    """
    config = load_config()

    # Get strategy parameters from config
    strategy_params = config.get('params', {})
    data_config = config.get('data', {})
    backtest_config = config.get('backtest', {})

    cerebro = bt.Cerebro()

    print("Loading data...")
    symbol = data_config.get('symbol', 'V-MA')
    data_v, data_ma = load_pair_data(symbol)
    cerebro.adddata(data_v)
    cerebro.adddata(data_ma)

    cerebro.addstrategy(PairsTradingStrategy)



    cerebro.broker.setcash(backtest_config.get('initial_cash', 100000))
    cerebro.broker.setcommission(commission=backtest_config.get('commission', 0.001))

    add_standard_analyzers(cerebro, prefix="", add_total_value=False)
    add_trade_logger(cerebro)


    # Run backtest and get results
    results = run_and_report(cerebro, prefix="", rnorm_key="rnorm")
    strat = results["strat"]
    sharpe_ratio = results["sharpe_ratio"]
    annual_return = results["annual_return"]
    max_drawdown = results["max_drawdown"]
    total_trades = results["total_trades"]
    final_value = results["final_value"]
    assert strat.bar_num == 451, f"Expected bar_num=451, got {strat.bar_num}"
    assert abs(final_value - 99699.43) < 0.01, f"Expected final_value=99699.43, got {final_value}"
    assert abs(sharpe_ratio - (-0.3156462969633222)) < 1e-6, f"Expected sharpe_ratio=-0.3156462969633222, got {sharpe_ratio}"
    assert abs(annual_return - (-0.0015160238352949257)) < 1e-6, f"Expected annual_return=-0.0015160238352949257, got {annual_return}"
    assert abs(max_drawdown - 1.1570119745556364) < 1e-6, f"Expected max_drawdown=0.0, got {max_drawdown}"

    print("\nTest passed!")


if __name__ == "__main__":
    # Import the strategy class
    from strategy_pairs_trading import PairsTradingStrategy

    print("=" * 60)
    print("Pairs Trading Strategy")
    print("=" * 60)
    run()
