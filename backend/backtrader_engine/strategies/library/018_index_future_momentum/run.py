#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Treasury Bond FuturesMACDStrategyBacktestRunscript

Load configuration from config.yaml，RunBacktestand verify resultsandmatch expected values。
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import os
from pathlib import Path

import backtrader as bt
import pandas as pd
import yaml
from backtrader.comminfo import ComminfoFuturesPercent

# Import strategy class
from strategy_index_future_momentum import TreasuryFuturesMacdStrategy

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_futures_data(variety: str = "T"):
    """Load futures data and construct index contract

    Args:
        variety: Variety code, default is T (Treasury futures)

    Returns:
        index_df: Index contract DataFrame
        data: Original data DataFrame
    """
    data = pd.read_csv(resolve_data_path("CFFEX_Futures_Contract_Data.csv"), index_col=0)
    data = data[data['variety'] == variety]
    data['datetime'] = pd.to_datetime(data['date'], format="%Y%m%d")
    data = data.dropna()

    # Synthesize index contract weighted by open interest
    result = []
    for index, df in data.groupby("datetime"):
        total_open_interest = df['open_interest'].sum()
        open_price = (df['open'] * df['open_interest']).sum() / total_open_interest
        high_price = (df['high'] * df['open_interest']).sum() / total_open_interest
        low_price = (df['low'] * df['open_interest']).sum() / total_open_interest
        close_price = (df['close'] * df['open_interest']).sum() / total_open_interest
        volume = (df['volume'] * df['open_interest']).sum() / total_open_interest
        open_interest = df['open_interest'].mean()
        result.append([index, open_price, high_price, low_price, close_price, volume, open_interest])

    index_df = pd.DataFrame(result, columns=['datetime', 'open', 'high', 'low', 'close', 'volume', 'openinterest'])
    index_df.index = pd.to_datetime(index_df['datetime'])
    index_df = index_df.drop(["datetime"], axis=1)

    return index_df, data


def run():
    """RunBacktest"""
    # Load configuration
    config = load_config()
    params = config['params']
    data_config = config['data']
    backtest_config = config['backtest']

    cerebro = bt.Cerebro(stdstats=True)

    # Loadfutures data
    print("Loading futures data...")
    index_df, data = load_futures_data(data_config['symbol'])
    print(f"Index data range: {index_df.index[0]} to {index_df.index[-1]}, total {len(index_df)} bars")

    # Loadindex contract
    feed = bt.feeds.PandasDirectData(dataname=index_df)
    cerebro.adddata(feed, name='index')
    comm = ComminfoFuturesPercent(
        commission=backtest_config['commission'],
        margin=backtest_config['margin'],
        mult=backtest_config['mult']
    )
    cerebro.broker.addcommissioninfo(comm, name="index")

    # Loadspecific contractData
    contract_count = 0
    for symbol, df in data.groupby("symbol"):
        df.index = pd.to_datetime(df['datetime'])
        df = df[['open', 'high', 'low', 'close', 'volume', 'open_interest']]
        df.columns = ['open', 'high', 'low', 'close', 'volume', 'openinterest']
        feed = bt.feeds.PandasDirectData(dataname=df)
        cerebro.adddata(feed, name=symbol)
        comm = ComminfoFuturesPercent(
            commission=backtest_config['commission'],
            margin=backtest_config['margin'],
            mult=backtest_config['mult']
        )
        cerebro.broker.addcommissioninfo(comm, name=symbol)
        contract_count += 1

    print(f"Successfully loaded {contract_count} contracts")

    # Set initial capital
    cerebro.broker.setcash(backtest_config['initial_cash'])

    # AddStrategy
    cerebro.addstrategy(



        TreasuryFuturesMacdStrategy,
        period_me1=params['period_me1'],
        period_me2=params['period_me2'],
        period_dif=params['period_dif']
    )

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
    # Asserttest results（andoriginaltestfile is completely consistent）
    assert strat.bar_num == 1990, f"Expected bar_num=1990, got {strat.bar_num}"
    assert strat.buy_count == 38, f"Expected buy_count=38, got {strat.buy_count}"
    assert strat.sell_count == 38, f"Expected sell_count=38, got {strat.sell_count}"
    assert total_trades == 90, f"Expected total_trades=90, got {total_trades}"
    assert abs(sharpe_ratio - (-700.977360693882)) < 1e-6, f"Expected sharpe_ratio=-700.977360693882, got {sharpe_ratio}"
    assert abs(annual_return - (-2.2430503547013427e-06)) < 1e-12, f"Expected annual_return=-2.2430503547013427e-06, got {annual_return}"
    assert abs(max_drawdown - 6.587175196273877e-05) < 1e-9, f"Expected max_drawdown=6.587175196273877e-05, got {max_drawdown}"
    assert abs(final_value - 999982.2871600012) < 0.01, f"Expected final_value=999982.2871600012, got {final_value}"

    print("\nAll tests passed!")
    return True


if __name__ == "__main__":
    print("=" * 60)
    print("Treasury Futures MACD Strategy Backtest")
    print("=" * 60)
    run()
