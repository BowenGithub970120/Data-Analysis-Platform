"""Run script for BOLLKDJ Bollinger Bands + KDJ strategy.

This script loads configuration from config.yaml, runs a backtest on
Shanghai stock data (sh600000.csv), and validates results against
expected values.

Usage:
    python run.py
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import os
from pathlib import Path

import backtrader as bt
import pandas as pd
from strategy_boll_kdj import BOLLKDJStrategy, load_config

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_sh600000_data():
    """Load Shanghai stock data (sh600000.csv) for backtesting.

    Returns:
        bt.feeds.PandasData: Data feed configured with OHLCV data.

    Raises:
        FileNotFoundError: If the data file cannot be located.
    """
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
    """Run the BOLLKDJ Bollinger Bands + KDJ strategy backtest.

    This function:
    1. Loads configuration from config.yaml
    2. Creates a Cerebro backtest engine
    3. Loads Shanghai stock data
    4. Adds the BOLLKDJStrategy with configured parameters
    5. Runs the backtest with analyzers
    6. Validates results against expected values

    Expected Results:
        - bar_num: 5363
        - buy_count: 82
        - sell_count: 81
        - total_trades: 66
        - final_value: 75609.19
        - sharpe_ratio: -0.08347216120029895
        - annual_return: -0.012927216297173407
        - max_drawdown: 0.6605349686435283
    """
    # Load configuration
    config = load_config()
    params = config.get('params', {})
    backtest_config = config.get('backtest', {})

    cerebro = bt.Cerebro(stdstats=True)
    initial_cash = backtest_config.get('initial_cash', 100000.0)
    cerebro.broker.setcash(initial_cash)

    print("Loading Shanghai stock data...")
    data_feed = load_sh600000_data()
    cerebro.adddata(data_feed, name="SH600000")

    cerebro.addstrategy(BOLLKDJStrategy,



                       boll_period=params.get('boll_period', 53),
                       boll_mult=params.get('boll_mult', 2),
                       kdj_period=params.get('kdj_period', 9),
                       kdj_ma1=params.get('kdj_ma1', 3),
                       kdj_ma2=params.get('kdj_ma2', 3),
                       price_diff=params.get('price_diff', 0.5))

    cerebro.addanalyzer(bt.analyzers.TotalValue, _name="my_value")
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="my_sharpe")
    cerebro.addanalyzer(bt.analyzers.Returns, _name="my_returns")
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name="my_drawdown")
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name="my_trade_analyzer")
    add_trade_logger(cerebro)


    # Run backtest and get results
    results = run_and_report(cerebro, prefix="my_", rnorm_key="rnorm")
    strat = results["strat"]
    sharpe_ratio = results["sharpe_ratio"]
    annual_return = results["annual_return"]
    max_drawdown = results["max_drawdown"]
    total_trades = results["total_trades"]
    final_value = results["final_value"]
    assert strat.bar_num == 5363, f"Expected bar_num=5363, got {strat.bar_num}"
    assert strat.buy_count == 82, f"Expected buy_count=82, got {strat.buy_count}"
    assert strat.sell_count == 81, f"Expected sell_count=81, got {strat.sell_count}"
    assert total_trades == 66, f"Expected total_trades=66, got {total_trades}"
    assert abs(final_value - 75609.19) < 0.01, f"Expected final_value=75609.19, got {final_value}"
    assert abs(sharpe_ratio - (-0.08347216120029895)) < 1e-6, f"Expected sharpe_ratio=-0.08347216120029895, got {sharpe_ratio}"
    assert abs(annual_return - (-0.012927216297173407)) < 1e-6, f"Expected annual_return=-0.012927216297173407, got {annual_return}"
    assert abs(max_drawdown - 0.6605349686435283) < 1e-6, f"Expected max_drawdown=0.6605349686435283, got {max_drawdown}"

    print("\nTest passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("BOLLKDJ Bollinger Bands + KDJ Strategy Run")
    print("=" * 60)
    run()
