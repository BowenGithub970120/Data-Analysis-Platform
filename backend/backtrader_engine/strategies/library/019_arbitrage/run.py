#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Treasury Bond Futures Inter-month Arbitrage Strategy Backtest Runscript

Load configuration from config.yaml, run backtest and verify results against expected values.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import sys
from pathlib import Path

# Allow standalone execution: python 019_arbitrage/run.py
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import backtrader as bt
import pandas as pd
from backtrader.comminfo import ComminfoFuturesPercent

from _shared import (
    add_standard_analyzers,
    add_trade_logger,
    create_cerebro,
    load_config,
    resolve_data_path,
    run_and_report,
)

# Import strategy class
from strategy_arbitrage import TreasuryFuturesSpreadArbitrageStrategy

BASE_DIR = Path(__file__).resolve().parent


def load_futures_data(variety: str = "T"):
    """Load futures data and construct index contract

    Args:
        variety: Variety code, default is T (Treasury futures)

    Returns:
        index_df: Index contract DataFrame
        data: Original data DataFrame
    """
    data = pd.read_csv(resolve_data_path("CFFEX_Futures_Contract_Data.csv"), index_col=0)
    data = data[data["variety"] == variety]
    data["datetime"] = pd.to_datetime(data["date"], format="%Y%m%d")
    data = data.dropna()

    # Synthesize index contract weighted by open interest
    result = []
    for index, df in data.groupby("datetime"):
        total_open_interest = df["open_interest"].sum()
        open_price = (df["open"] * df["open_interest"]).sum() / total_open_interest
        high_price = (df["high"] * df["open_interest"]).sum() / total_open_interest
        low_price = (df["low"] * df["open_interest"]).sum() / total_open_interest
        close_price = (df["close"] * df["open_interest"]).sum() / total_open_interest
        volume = (df["volume"] * df["open_interest"]).sum() / total_open_interest
        open_interest = df["open_interest"].mean()
        result.append([index, open_price, high_price, low_price, close_price, volume, open_interest])

    index_df = pd.DataFrame(
        result, columns=["datetime", "open", "high", "low", "close", "volume", "openinterest"]
    )
    index_df.index = pd.to_datetime(index_df["datetime"])
    index_df = index_df.drop(["datetime"], axis=1)

    return index_df, data


def run():
    """Run Backtest"""
    # Load configuration
    config = load_config()
    params = config["params"]
    data_config = config["data"]
    backtest_config = config["backtest"]

    cerebro = bt.Cerebro(stdstats=True)

    # Load futures data
    print("Loading futures data...")
    index_df, data = load_futures_data(data_config["symbol"])
    print(f"Index data range: {index_df.index[0]} to {index_df.index[-1]}, total {len(index_df)} bars")

    # Load index contract
    feed = bt.feeds.PandasDirectData(dataname=index_df)
    cerebro.adddata(feed, name="index")
    comm = ComminfoFuturesPercent(
        commission=backtest_config["commission"],
        margin=backtest_config["margin"],
        mult=backtest_config["mult"],
    )
    cerebro.broker.addcommissioninfo(comm, name="index")

    # Load specific contract data
    contract_count = 0
    for symbol, df in data.groupby("symbol"):
        df.index = pd.to_datetime(df["datetime"])
        df = df[["open", "high", "low", "close", "volume", "open_interest"]]
        df.columns = ["open", "high", "low", "close", "volume", "openinterest"]
        feed = bt.feeds.PandasDirectData(dataname=df)
        cerebro.adddata(feed, name=symbol)
        comm = ComminfoFuturesPercent(
            commission=backtest_config["commission"],
            margin=backtest_config["margin"],
            mult=backtest_config["mult"],
        )
        cerebro.broker.addcommissioninfo(comm, name=symbol)
        contract_count += 1

    print(f"Successfully loaded {contract_count} contracts")

    # Set initial capital
    cerebro.broker.setcash(backtest_config["initial_cash"])

    # Add Strategy
    cerebro.addstrategy(
        TreasuryFuturesSpreadArbitrageStrategy,
        spread_low=params["spread_low"],
        spread_high=params["spread_high"],
    )

    # Add analyzers and logger
    add_standard_analyzers(cerebro, prefix="my_", add_total_value=True)
    add_trade_logger(cerebro)

    # Run backtest
    print("\nStarting backtest...")
    results = run_and_report(
        cerebro, title="Treasury Bond Futures Spread Arbitrage Backtest Results", prefix="my_"
    )

    # Assert test results (completely consistent with original test file)
    strat = results["strat"]
    assert strat.bar_num == 1990, f"Expected bar_num=1990, got {strat.bar_num}"
    assert strat.buy_count == 6, f"Expected buy_count=6, got {strat.buy_count}"
    assert strat.sell_count == 6, f"Expected sell_count=6, got {strat.sell_count}"
    assert results["total_trades"] == 86, f"Expected total_trades=86, got {results['total_trades']}"
    # final_value tolerance: 0.01, other metrics tolerance: 1e-6
    assert abs(results["sharpe_ratio"] - (-2.2441169934564518)) < 1e-6, (
        f"Expected sharpe_ratio=-2.2441169934564518, got {results['sharpe_ratio']}"
    )
    assert abs(results["annual_return"] - (-0.010775454009696908)) < 1e-6, (
        f"Expected annual_return=-0.010775454009696908, got {results['annual_return']}"
    )
    # max_drawdown: run_and_report returns raw drawdown (e.g. 8.693), need /100
    assert abs(results["max_drawdown"] / 100 - 0.08693210999999486) < 1e-6, (
        f"Expected max_drawdown=0.08693210999999486, got {results['max_drawdown'] / 100}"
    )
    assert abs(results["final_value"] - 918003.8900000055) < 0.01, (
        f"Expected final_value=918003.8900000055, got {results['final_value']}"
    )

    print("\nAll tests passed!")
    return True


if __name__ == "__main__":
    print("=" * 60)
    print("Treasury Bond Futures Inter-Delivery Spread Arbitrage Strategy Test")
    print("=" * 60)
    run()
