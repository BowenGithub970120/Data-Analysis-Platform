"""Run script for BollReverser Bollinger Band reversal strategy.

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
from strategy_boll_reverser import BollReverserStrategy, load_config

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
    """Run the BollReverser Bollinger Band reversal strategy backtest.

    This function:
    1. Loads configuration from config.yaml
    2. Creates a Cerebro backtest engine
    3. Loads Shanghai stock data
    4. Adds the BollReverserStrategy with configured parameters
    5. Runs the backtest with analyzers
    6. Validates results against expected values

    Expected Results:
        - bar_num: 5364
        - buy_count: 87
        - sell_count: 47
        - win_count: 28
        - loss_count: 19
        - total_trades: 48
        - final_value: 19,875.22
        - sharpe_ratio: 0.21162837519058628
        - annual_return: -0.07243305202540544
        - max_drawdown: 3.9763680700930992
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

    cerebro.addstrategy(BollReverserStrategy, period_boll=params.get('period_boll', 52))




    # Add performance analyzers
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
    # Assert exact values match expected
    assert strat.bar_num == 5364
    assert strat.buy_count == 87, f"Expected buy_count=87, got {strat.buy_count}"
    assert strat.sell_count == 47, f"Expected sell_count=47, got {strat.sell_count}"
    assert strat.win_count == 28, f"Expected win_count=28, got {strat.win_count}"
    assert strat.loss_count == 19, f"Expected loss_count=19, got {strat.loss_count}"
    assert total_trades == 48, f"Expected total_trades=48, got {total_trades}"
    assert abs(final_value - 19875.22) < 0.01, f"Expected final_value=19875.22, got {final_value}"
    assert abs(sharpe_ratio-0.21162837519058628)<1e-6, f"sharpe_ratio={sharpe_ratio} out of range"
    assert abs(annual_return - (-0.07243305202540544)) < 1e-6, f"Expected annual_return=-0.07243305202540544, got {annual_return}"
    assert abs(max_drawdown - 3.9763680700930992) < 1e-6, f"Expected max_drawdown=0.8679098802262411, got {max_drawdown}"

    print("\nTest passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("BollReverser Bollinger Band reversal strategy run")
    print("=" * 60)
    run()
