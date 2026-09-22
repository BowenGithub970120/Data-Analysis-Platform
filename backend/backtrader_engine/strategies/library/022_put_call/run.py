#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Put/CallPut/Call Ratio SentimentStrategyBacktestRunscript

Load configuration from config.yaml，RunBacktestand verify resultsandmatch expected values。
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
import yaml

# Import strategy classand data class
from strategy_put_call import PutCallStrategy, SPYPutCallData

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_data():
    """LoadSPY + Put/CallratioData"""
    data_path = resolve_data_path("spy-put-call-fear-greed-vix.csv")
    data_feed = SPYPutCallData(
        dataname=str(data_path),
        fromdate=datetime.datetime(2011, 1, 1),
        todate=datetime.datetime(2021, 12, 31),
    )
    return data_feed


def run():
    """RunBacktest"""
    # Load configuration
    config = load_config()
    params = config['params']
    backtest_config = config['backtest']

    # Create cerebroEngine
    cerebro = bt.Cerebro(stdstats=True)

    # Set initial capital
    cerebro.broker.setcash(backtest_config['initial_cash'])

    # LoadSPY + Put/CallratioData
    print("Loading SPY + Put/Call data...")
    data_feed = load_data()
    cerebro.adddata(data_feed, name="SPY")

    # AddStrategyand default parameters
    cerebro.addstrategy(



        PutCallStrategy,
        high_threshold=params['high_threshold'],
        low_threshold=params['low_threshold'],
    )

    # Addperformance analyzers
    cerebro.addanalyzer(bt.analyzers.TotalValue, _name="my_value")
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="my_sharpe")
    cerebro.addanalyzer(bt.analyzers.Returns, _name="my_returns")
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name="my_drawdown")
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name="my_trade_analyzer")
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
    assert strat.bar_num == 2445, f"Expected bar_num=2445, got {strat.bar_num}"
    assert strat.buy_count == 6, f"Expected buy_count=6, got {strat.buy_count}"
    assert strat.sell_count == 3, f"Expected sell_count=3, got {strat.sell_count}"
    assert strat.win_count == 3, f"Expected win_count=3, got {strat.win_count}"
    assert strat.loss_count == 0, f"Expected loss_count=0, got {strat.loss_count}"
    assert total_trades == 3, f"Expected total_trades=3, got {total_trades}"
    assert abs(sharpe_ratio - 0.8266766851573092) < 1e-6, f"Expected sharpe_ratio=0.8266766851573092, got {sharpe_ratio}"
    assert abs(annual_return - (0.09446114583761168)) < 1e-6, f"Expected annual_return=0.09446114583761168, got {annual_return}"
    assert abs(max_drawdown - 0.24769723055528914) < 1e-6, f"Expected max_drawdown=0.24769723055528914, got {max_drawdown}"
    assert abs(final_value - 240069.35) < 0.01, f"Expected final_value=240069.35, got {final_value}"

    print("\nTest passed!")
    return True


if __name__ == "__main__":
    print("=" * 60)
    print("Put/Call Ratio Strategy Test")
    print("=" * 60)
    run()
