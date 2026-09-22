"""Run script for Hans123 Intraday Breakout Strategy.

This script runs the Hans123 intraday breakout strategy using rebar
futures data RB889.csv. The strategy is based on breakout of high/low
points from first N bars after market open, with moving average filter.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import os
from pathlib import Path
from typing import Any

import backtrader as bt
import pandas as pd
import yaml
from backtrader.comminfo import ComminfoFuturesPercent

# Import strategy and data feed from strategy_hanse123.py
from strategy_hanse123 import Hans123Strategy, RbPandasFeed

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_rb889_data(filename: str = "RB889.csv", max_rows: int = 50000) -> pd.DataFrame:
    """Load rebar futures data.

    Maintains original data loading logic while limiting data rows to speed up testing.

    Args:
        filename: Name of the CSV file to load.
        max_rows: Maximum number of rows to load (for faster testing).

    Returns:
        DataFrame containing the loaded and processed futures data.
    """
    df = pd.read_csv(resolve_data_path(filename))
    # Only keep these columns from the data
    df = df[['datetime', 'open', 'high', 'low', 'close', 'volume', 'open_interest']]
    df.columns = ['datetime', 'open', 'high', 'low', 'close', 'volume', 'openinterest']
    # Sort and remove duplicates
    df = df.sort_values("datetime")
    df = df.drop_duplicates("datetime")
    df.index = pd.to_datetime(df['datetime'])
    df = df[['open', 'high', 'low', 'close', 'volume', 'openinterest']]
    # Remove erroneous data with close price of 0
    df = df.astype("float")
    df = df[(df["open"] > 0) & (df['close'] > 0)]
    # Limit data rows to speed up testing
    if max_rows and len(df) > max_rows:
        df = df.iloc[-max_rows:]
    return df


def run():
    """Run the Hans123 intraday breakout strategy backtest.

    This test function:
    1. Loads RB889 rebar futures data from CSV file
    2. Configures cerebro with data feed, commission info, and strategy
    3. Runs backtest with Hans123 strategy (MA period=200, bar_num=2)
    4. Collects performance metrics (Sharpe ratio, returns, drawdown, trades)
    5. Asserts that results match expected values

    Raises:
        AssertionError: If any of the test assertions fail (bar count, trade counts,
            Sharpe ratio, annual return, max drawdown, or final value).
        FileNotFoundError: If RB889.csv data file cannot be located.
    """
    # Load configuration
    config = load_config()
    params = config.get('params', {})
    data_config = config.get('data', {})
    backtest_config = config.get('backtest', {})

    # Create cerebro
    cerebro = bt.Cerebro(stdstats=True)

    # Load data
    print("Loading rebar futures data...")
    data_filename = data_config.get('symbol', 'RB889') + '.csv'
    df = load_rb889_data(data_filename)
    print(f"Data range: {df.index[0]} to {df.index[-1]}, total {len(df)} bars")

    # Use RbPandasFeed to load data
    name = "RB"
    feed = RbPandasFeed(dataname=df)
    cerebro.adddata(feed, name=name)

    # Set contract trading information
    comm = ComminfoFuturesPercent(
        commission=backtest_config.get('commission', 0.0001),
        margin=backtest_config.get('margin', 0.10),
        mult=backtest_config.get('mult', 10)
    )
    cerebro.broker.addcommissioninfo(comm, name=name)
    cerebro.broker.setcash(backtest_config.get('initial_cash', 1000000.0))

    # Add strategy with parameters from config
    cerebro.addstrategy(Hans123Strategy,
                       ma_period=params.get('ma_period', 200),
                       bar_num=params.get('bar_num', 2))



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
    assert strat.bar_num == 49801, f"Expected bar_num=49801, got {strat.bar_num}"
    assert strat.buy_count == 346, f"Expected buy_count=346, got {strat.buy_count}"
    assert strat.sell_count == 252, f"Expected sell_count=252, got {strat.sell_count}"
    assert total_trades == 598, f"Expected total_trades=598, got {total_trades}"
    assert abs(sharpe_ratio - (-0.38853827472284613)) < 1e-6, f"Expected sharpe_ratio=-0.38853827472284613, got {sharpe_ratio}"
    assert abs(annual_return - (-0.05485916735255581)) < 1e-6, f"Expected annual_return=-0.05485916735255581, got {annual_return}"
    assert abs(max_drawdown - 0.34452640045840965) < 1e-6, f"Expected max_drawdown=0.34452640045840965, got {max_drawdown}"
    assert abs(final_value - 844664.1285503485) < 0.01, f"Expected final_value=844664.13, got {final_value}"

    print("\nAll tests passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("Hans123 Intraday Breakout Strategy")
    print("=" * 60)
    run()
