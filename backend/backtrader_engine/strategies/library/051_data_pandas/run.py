#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run module for Pandas Data Loading Strategy.

This module runs the Pandas data loading backtest using the configuration
from config.yaml and the SimpleMAStrategy from strategy_data_pandas.py.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import os
from pathlib import Path

import backtrader as bt
import pandas as pd
import yaml
from strategy_data_pandas import SimpleMAStrategy, load_data_from_pandas

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_pandas_dataframe(filename):
    """Load CSV data into a Pandas DataFrame.

    Args:
        filename: The data file name.

    Returns:
        pd.DataFrame: DataFrame with OHLCV data.
    """
    data_path = resolve_data_path(filename)
    dataframe = pd.read_csv(
        str(data_path),
        header=0,
        parse_dates=True,
        index_col=0,
    )
    return dataframe


def run():
    """Run the Pandas data loading backtest.

    This function:
    1. Loads configuration from config.yaml
    2. Creates and configures a Cerebro engine
    3. Loads data from CSV into Pandas DataFrame
    4. Converts DataFrame to Backtrader data feed
    5. Runs the SimpleMAStrategy with multiple analyzers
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

    # Load data using Pandas
    print("Loading data...")
    dataframe = load_pandas_dataframe("2005-2006-day-001.txt")
    print(f"DataFrame shape: {dataframe.shape}")

    # Load data using PandasData
    data = load_data_from_pandas(dataframe, nocase=True)
    cerebro.adddata(data)

    # Add strategy with parameters from config
    cerebro.addstrategy(SimpleMAStrategy, **strategy_params)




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
    assert abs(final_value - 100496.68) < 0.01, f"Expected final_value=100496.68, got {final_value}"
    assert abs(sharpe_ratio - 0.7052880693319075) < 1e-6, f"Expected sharpe_ratio=0.7052880693319075, got {sharpe_ratio}"
    assert abs(annual_return - 0.0024415216620913218) < 1e-6, f"Expected annual_return=0.0024415216620913218, got {annual_return}"
    assert abs(max_drawdown - 0.35642156216533016) < 1e-6, f"Expected max_drawdown=0.35642156216533016, got {max_drawdown}"
    assert total_trades == 9, f"Expected total_trades=9, got {total_trades}"

    print("\nTest passed!")

    return {
        'bar_num': strat.bar_num,
        'buy_count': strat.buy_count,
        'sell_count': strat.sell_count,
        'total_trades': total_trades,
        'sharpe_ratio': sharpe_ratio,
        'annual_return': annual_return,
        'max_drawdown': max_drawdown,
        'final_value': final_value,
    }


if __name__ == "__main__":
    print("=" * 60)
    print("Data Pandas Data Loading Backtest")
    print("=" * 60)
    run()
