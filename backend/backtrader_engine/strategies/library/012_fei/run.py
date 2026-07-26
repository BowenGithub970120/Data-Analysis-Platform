"""Run script for Fei (Fei A'li Four-Price Improved Version) Futures Strategy.

This script runs the Fei A'li four-price improved version strategy using rebar
futures data RB889.csv. The strategy uses Bollinger Bands for filtering.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import os
from pathlib import Path
from typing import Any

import backtrader as bt
import pandas as pd
import yaml
from backtrader.comminfo import ComminfoFuturesPercent

# Import strategy and data feed from strategy_fei.py
from strategy_fei import FeiStrategy, RbPandasFeed

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_rb889_data(filename: str = "RB889.csv", max_rows: int = 50000) -> pd.DataFrame:
    """Load rebar futures data.

    Maintains original data loading logic and limits data rows to speed up testing.

    Args:
        filename: Name of the CSV file containing rebar futures data.
        max_rows: Maximum number of rows to load. If None, loads all data.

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
    """Run the Fei A'li four-price improved version strategy backtest.

    This function:
    1. Loads configuration from config.yaml
    2. Loads rebar futures data RB889.csv
    3. Creates and configures cerebro instance
    4. Runs the backtest
    5. Validates results against expected values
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
    cerebro.addstrategy(FeiStrategy,
                       boll_period=params.get('boll_period', 200),
                       boll_mult=params.get('boll_mult', 2))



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
    assert strat.buy_count == 212, f"Expected buy_count=212, got {strat.buy_count}"
    assert strat.sell_count == 130, f"Expected sell_count=130, got {strat.sell_count}"
    assert total_trades == 342, f"Expected total_trades=342, got {total_trades}"
    assert abs(sharpe_ratio - (-0.9102735975413994)) < 1e-6, f"Expected sharpe_ratio=-0.9102735975413994, got {sharpe_ratio}"
    assert abs(annual_return - (-0.09029688654771216)) < 1e-6, f"Expected annual_return=-0.09029688654771216, got {annual_return}"
    assert abs(max_drawdown - 0.3494575276331572) < 1e-6, f"Expected max_drawdown=0.3494575276331572, got {max_drawdown}"
    assert abs(final_value - 753399.3414635758) < 0.01, f"Expected final_value=753399.34, got {final_value}"

    print("\nAll tests passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("Fei (Fei A'li Four-Price Improved Version) Strategy")
    print("=" * 60)
    run()
