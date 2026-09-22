#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""BtcSentiment Bitcoin Sentiment strategy runner.

This module provides a run() function to execute the BtcSentiment strategy backtest.
It loads configuration from config.yaml, data from strategy_btc_sentiment module,
and runs the backtest with the same assertions as the original test file.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import datetime
import os
from pathlib import Path

import backtrader as bt
import yaml

# Import strategy class
from strategy_btc_sentiment import BtcSentimentStrategy

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_btc_data():
    """Load BTC price data and Google Trends sentiment data for backtesting.

    Returns:
        tuple: (btc_price_data_feed, gtrends_data_feed) for backtrader.
    """
    print("Loading BTC price data...")
    # First data source - BTC price data (Yahoo Finance CSV format)
    btc_price_path = resolve_data_path("BTCUSD_Weekly.csv")
    data1 = bt.feeds.YahooFinanceCSVData(
        dataname=str(btc_price_path),
        fromdate=datetime.datetime(2018, 1, 1),
        todate=datetime.datetime(2020, 1, 1),
        timeframe=bt.TimeFrame.Weeks
    )

    print("Loading Google Trends sentiment data...")
    # Second data source - Google Trends sentiment data
    gtrends_path = resolve_data_path("BTC_Gtrends.csv")
    data2 = bt.feeds.GenericCSVData(
        dataname=str(gtrends_path),
        fromdate=datetime.datetime(2018, 1, 1),
        todate=datetime.datetime(2020, 1, 1),
        nullvalue=0.0,
        dtformat='%Y-%m-%d',
        datetime=0,
        time=-1,
        high=-1,
        low=-1,
        open=-1,
        close=1,
        volume=-1,
        openinterest=-1,
        timeframe=bt.TimeFrame.Weeks
    )

    return data1, data2


def run():
    """Run the BtcSentiment strategy backtest.

    This function creates a cerebro instance, loads BTC price and sentiment data,
    runs the backtesting with BtcSentimentStrategy, and verifies results using
    assertions matching the original test file.

    Returns:
        Backtest results.
    """
    # Load configuration
    config = load_config()

    # Create cerebro
    cerebro = bt.Cerebro(stdstats=True)
    cerebro.broker.setcash(config['backtest']['initial_cash'])
    cerebro.broker.setcommission(commission=config['backtest']['commission'])

    # Load data
    btc_data, gtrends_data = load_btc_data()
    cerebro.adddata(btc_data, name="BTCUSD")
    cerebro.adddata(gtrends_data, name="BTC_Gtrends")

    # Add strategy with parameters from config
    params = config.get('params', {})
    cerebro.addstrategy(BtcSentimentStrategy, **params)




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
    # Assertions - ensure the strategy runs correctly (matching original test file)
    assert strat.bar_num == 189, f"Expected bar_num=189, got {strat.bar_num}"
    assert strat.buy_count == 16, f"Expected buy_count=16, got {strat.buy_count}"
    assert strat.sell_count == 16, f"Expected sell_count=16, got {strat.sell_count}"
    assert strat.win_count == 8, f"Expected win_count=8, got {strat.win_count}"
    assert strat.loss_count == 8, f"Expected loss_count=8, got {strat.loss_count}"
    assert total_trades == 16, f"Expected total_trades=16, got {total_trades}"
    assert abs(final_value - 15301.43) < 0.01, f"Expected final_value=15301.43, got {final_value}"
    assert abs(sharpe_ratio - 0.8009805278904287) < 1e-6, f"Expected sharpe_ratio=0.8009805278904287, got {sharpe_ratio}"
    assert abs(annual_return - (0.2369894360907055)) < 1e-6, f"Expected annual_return=0.2369894360907055, got {annual_return}"
    assert abs(max_drawdown - 17.49122338684014) < 1e-6, f"Expected max_drawdown=17.49122338684014, got {max_drawdown}"

    print("\nAll tests passed!")
    return results


if __name__ == "__main__":
    print("=" * 60)
    print("BtcSentiment Bitcoin Sentiment Strategy Run")
    print("=" * 60)
    run()
