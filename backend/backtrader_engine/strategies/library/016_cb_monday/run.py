"""Run script for Convertible Bond Friday High Premium Rate Rotation Strategy.

This script runs the convertible bond Friday rotation strategy using convertible
bond data. Every Friday, the strategy buys the 3 convertible bonds with highest
premium rates, closes positions next Friday and rebalances.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import os
from pathlib import Path
from typing import Any

import backtrader as bt
import pandas as pd
import yaml

# Import strategy and data feed from strategy_cb_monday.py
from strategy_cb_monday import ConvertibleBondFridayRotationStrategy, ExtendPandasFeed

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def clean_bond_data_with_premium():
    """Clean convertible bond data and return a dictionary of DataFrames with premium rates."""
    df = pd.read_csv(resolve_data_path('bond_merged_all_data.csv'))
    df.columns = ['symbol', 'bond_symbol', 'datetime', 'open', 'high', 'low', 'close', 'volume',
                  'pure_bond_value', 'convert_value', 'pure_bond_premium_rate', 'convert_premium_rate']
    df['datetime'] = pd.to_datetime(df['datetime'])
    df = df[df['datetime'] > pd.to_datetime("2018-01-01")]

    datas = {}
    for symbol, data in df.groupby('symbol'):
        data = data.set_index('datetime')
        data = data.drop(['symbol', 'bond_symbol'], axis=1)
        # Keep OHLCV and premium rate
        data = data[['open', 'high', 'low', 'close', 'volume', 'convert_premium_rate']]
        data.columns = ['open', 'high', 'low', 'close', 'volume', 'premium_rate']
        data = data.dropna()
        datas[symbol] = data.astype("float")

    return datas


def run():
    """Run the convertible bond Friday rotation strategy backtest.

    Run backtest using convertible bond data.
    """
    # Load configuration
    config = load_config()
    params = config.get('params', {})
    data_config = config.get('data', {})
    backtest_config = config.get('backtest', {})

    cerebro = bt.Cerebro(stdstats=True)

    # Load index data
    print("Loading index data...")
    index_data = pd.read_csv(resolve_data_path('bond_index_000000.csv'))
    index_data.index = pd.to_datetime(index_data['datetime'])
    index_data = index_data[index_data.index > pd.to_datetime("2018-01-01")]
    index_data = index_data.drop(['datetime'], axis=1)
    # Add a premium_rate column with default value 0
    index_data['premium_rate'] = 0.0
    print(f"Index data range: {index_data.index[0]} to {index_data.index[-1]}, total {len(index_data)} bars")

    feed = ExtendPandasFeed(dataname=index_data)
    cerebro.adddata(feed, name='000000')

    # Clean and load convertible bond data
    print("\nLoading convertible bond data...")
    datas = clean_bond_data_with_premium()
    print(f"Total convertible bonds: {len(datas)}")

    added_count = 0
    max_bonds = 30  # Limit the number of bonds to speed up testing
    for symbol, data in datas.items():
        if len(data) > 30:
            if added_count >= max_bonds:
                break
            feed = ExtendPandasFeed(dataname=data)
            cerebro.adddata(feed, name=symbol)
            added_count += 1

    print(f"Successfully added {added_count} convertible bond data feeds")

    # Set commission and initial capital
    cerebro.broker.setcommission(commission=backtest_config.get('commission', 0.0005))
    cerebro.broker.setcash(backtest_config.get('initial_cash', 1000000.0))

    # Add strategy
    cerebro.addstrategy(ConvertibleBondFridayRotationStrategy,



                       hold_num=params.get('hold_num', 3))

    add_standard_analyzers(cerebro, prefix="my_", add_total_value=True)
    add_trade_logger(cerebro)

    # Run backtest

    # Run backtest and get results
    results = run_and_report(cerebro, prefix="my_", rnorm_key="rnorm")
    strat = results["strat"]
    sharpe_ratio = results["sharpe_ratio"]
    annual_return = results["annual_return"]
    max_drawdown = results["max_drawdown"]
    total_trades = results["total_trades"]
    final_value = results["final_value"]
    # Assert test results (exact values from original test)
    assert strat.bar_num == 1885, f"Expected bar_num=1885, got {strat.bar_num}"
    assert strat.buy_count == 1119, f"Expected buy_count=1119, got {strat.buy_count}"
    assert strat.sell_count == 1116, f"Expected sell_count=1116, got {strat.sell_count}"
    assert total_trades == 1117, f"Expected total_trades=1117, got {total_trades}"
    assert abs(sharpe_ratio-(-0.13455036625145408))<1e-6, f"Expected sharpe_ratio=-0.13455036625145442, got {sharpe_ratio}"
    assert abs(annual_return-0.005213988514988448)<1e-6, f"Expected annual_return=0.005213988514988448, got {annual_return}"
    assert abs(max_drawdown-0.134336302193658)<1e-6, f"Expected max_drawdown=0.134336302193658, got {max_drawdown}"
    assert abs(final_value - 1039666.6544150009)<1e-6, f"Expected final_value=1039666.6544150009, got {final_value}"

    print("\nAll tests passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("Convertible Bond Friday High Premium Rate Rotation Strategy")
    print("=" * 60)
    run()
