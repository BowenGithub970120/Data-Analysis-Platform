"""Run script for BollEMA Bollinger Bands + EMA strategy.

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
from strategy_boll_ema import BollEMAStrategy, load_config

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
    # Filter for test date range
    df = df[(df.index >= '2000-01-01') & (df.index <= '2022-12-31')]
    # Remove invalid data points
    df = df[df['close'] > 0]

    # Select required OHLCV columns
    df = df[['open', 'high', 'low', 'close', 'volume']]

    # Create data feed with column mapping
    data_feed = bt.feeds.PandasData(
        dataname=df,
        datetime=None,  # Using index as datetime
        open=0,
        high=1,
        low=2,
        close=3,
        volume=4,
        openinterest=-1,
    )
    return data_feed


def run():
    """Run the BollEMA Bollinger Bands + EMA strategy backtest.

    This function:
    1. Loads configuration from config.yaml
    2. Creates a Cerebro backtest engine
    3. Loads Shanghai stock data
    4. Adds the BollEMAStrategy with configured parameters
    5. Runs the backtest with analyzers
    6. Validates results against expected values

    Expected Results:
        - bar_num: 5280
        - buy_count: 43
        - sell_count: 44
        - win_count: 10
        - loss_count: 26
        - total_trades: 37
        - final_value: 705655.57
        - sharpe_ratio: 0.33646909650176043
        - annual_return: 0.09519461079565394
        - max_drawdown: 0.4537757234136652
    """
    # Load configuration
    config = load_config()
    params = config.get('params', {})
    backtest_config = config.get('backtest', {})

    cerebro = bt.Cerebro(stdstats=True, runonce=False)
    initial_cash = backtest_config.get('initial_cash', 100000.0)
    cerebro.broker.setcash(initial_cash)

    print("Loading Shanghai stock data...")
    data_feed = load_sh600000_data()
    cerebro.adddata(data_feed, name="SH600000")

    # Add strategy with specified parameters
    cerebro.addstrategy(BollEMAStrategy,



                       period_boll=params.get('period_boll', 136),
                       period_ema=params.get('period_ema', 99),
                       boll_diff=params.get('boll_diff', 0.5),
                       price_diff=params.get('price_diff', 0.3))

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
    # Assert expected values with strict tolerances
    assert strat.bar_num == 5280
    assert strat.buy_count == 43, f"Expected buy_count=43, got {strat.buy_count}"
    assert strat.sell_count == 44, f"Expected sell_count=44, got {strat.sell_count}"
    assert strat.win_count == 10, f"Expected win_count=10, got {strat.win_count}"
    assert strat.loss_count == 26, f"Expected loss_count=26, got {strat.loss_count}"
    assert total_trades == 37, f"Expected total_trades=37, got {total_trades}"
    assert abs(final_value - 705655.57) < 1e-2, f"Expected final_value=705655.57, got {final_value}"
    assert abs(sharpe_ratio - 0.33646909650176043) < 1e-6, f"sharpe_ratio={sharpe_ratio} out of range"
    assert abs(annual_return - 0.09519461079565394) < 1e-6, f"annual_return={annual_return} out of range"
    assert abs(max_drawdown - 0.4537757234136652) < 1e-6, f"max_drawdown={max_drawdown} out of range"

    print("\nTest passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("BollEMA Bollinger Bands + EMA Strategy Run")
    print("=" * 60)
    run()
