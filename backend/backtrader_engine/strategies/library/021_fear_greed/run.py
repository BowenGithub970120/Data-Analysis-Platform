#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Fear and Greed IndexStrategyBacktestRunscript

Load configuration from config.yaml，RunBacktestand verify resultsandmatch expected values。
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
import yaml

# Import strategy classand data class
from strategy_fear_greed import FearGreedStrategy, SPYFearGreedData

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_data():
    """LoadSPY + Fear & GreedData"""
    data_path = resolve_data_path("spy-put-call-fear-greed-vix.csv")
    data_feed = SPYFearGreedData(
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
    data_config = config['data']
    backtest_config = config['backtest']

    # Create cerebro
    cerebro = bt.Cerebro(stdstats=True)

    # Set initial capital
    cerebro.broker.setcash(backtest_config['initial_cash'])

    # Load data (datas[0])
    print("Loading SPY + Fear & Greed data...")
    data_feed = load_data()
    cerebro.adddata(data_feed, name="SPY")

    # AddStrategy
    cerebro.addstrategy(



        FearGreedStrategy,
        fear_threshold=params['fear_threshold'],
        greed_threshold=params['greed_threshold'],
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
    # Assert - EnsureStrategyRun correctly
    assert strat.bar_num == 2445, f"Expected bar_num=2445, got {strat.bar_num}"
    assert strat.buy_count == 6, f"Expected buy_count=6, got {strat.buy_count}"
    assert strat.sell_count == 2, f"Expected sell_count=2, got {strat.sell_count}"
    assert strat.win_count == 2, f"Expected win_count=2, got {strat.win_count}"
    assert strat.loss_count == 0, f"Expected loss_count=0, got {strat.loss_count}"
    assert total_trades == 3, f"Expected total_trades=3, got {total_trades}"
    assert abs(sharpe_ratio - 0.8915453296028274) < 1e-6, f"Expected sharpe_ratio=0.8915453296028274, got {sharpe_ratio}"
    assert abs(annual_return - (0.11230697705249652)) < 1e-6, f"Expected annual_return=0.11230697705249652, got {annual_return}"
    assert abs(max_drawdown - 0.2428350846476322) < 1e-6, f"Expected max_drawdown=0.2428350846476322, got {max_drawdown}"
    assert abs(final_value - 280859.6) < 0.01, f"Expected final_value=280859.60, got {final_value}"

    print("\nTest passed!")
    return True


if __name__ == "__main__":
    print("=" * 60)
    print("Fear & Greed Sentiment Indicator Strategy Test")
    print("=" * 60)
    run()
