"""Run script for ETF Rotation Strategy.

This script runs an ETF rotation strategy that rotates between SSE 50 ETF and
ChiNext ETF based on momentum indicators. The strategy uses moving average
ratios to determine which ETF shows stronger momentum and allocates capital
accordingly.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

import os
from pathlib import Path
from typing import Any

import backtrader as bt
import pandas as pd
import yaml

# Import strategy from strategy_etf_rotation.py
from strategy_etf_rotation import EtfRotationStrategy

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_etf_data(filename: str) -> pd.DataFrame:
    """Load ETF data from CSV file and prepare for backtrader.

    This function reads ETF price data from a CSV file with two columns
    (date and closing price), then augments it with the additional columns
    required by backtrader (open, high, low, volume, openinterest).

    The input CSV format should be:
    - Skip 1 header row
    - Column 0: Date (FSRQ format or similar)
    - Column 1: Closing price

    Since only closing prices are available, open/high/low are set to the
    close value, and volume/openinterest are set to dummy values.

    Args:
        filename: Name of the CSV file to load (e.g., 'SSE50_ETF.csv').
            The file is located using resolve_data_path().

    Returns:
        DataFrame with datetime index and columns:
            - open: Opening price (equal to close)
            - high: Highest price (equal to close)
            - low: Lowest price (equal to close)
            - close: Closing price (from input data)
            - volume: Trading volume (dummy value: 1000000)
            - openinterest: Open interest (dummy value: 1000000)

    Raises:
        FileNotFoundError: If the data file cannot be located.
        ValueError: If the CSV file format is invalid.
    """
    df = pd.read_csv(resolve_data_path(filename), skiprows=1, header=None)
    df.columns = ['datetime', 'close']
    df['open'] = df['close']
    df['high'] = df['close']
    df['low'] = df['close']
    df['volume'] = 1000000
    df['openinterest'] = 1000000
    df.index = pd.to_datetime(df['datetime'])
    df = df[['open', 'high', 'low', 'close', 'volume', 'openinterest']]
    df = df.astype('float')
    return df


def run():
    """Run the ETF rotation strategy backtest with historical data.

    This end-to-end test loads historical data for SSE 50 ETF and ChiNext ETF,
    runs the EtfRotationStrategy backtest, and validates the results against
    expected performance metrics.

    Test Configuration:
        - Initial Capital: 50,000
        - Commission: 0.02% (0.0002)
        - MA Period: 20 days
        - Data: SSE 50 ETF and ChiNext ETF from 2011-09-20 onwards
        - Start date: 2011-09-20 (filtered after loading)

    Assertions:
        - bar_num == 2600 (total bars processed)
        - buy_count > 0 (at least one buy order)
        - sell_count > 0 (at least one sell order)
        - total_trades > 0 (at least one completed trade)
        - sharpe_ratio == 0.5429576897026931 (exact value)
        - annual_return == 0.16189795444232807 (exact value)
        - max_drawdown == 0.3202798124215756 (exact value)
        - final_value == 235146.28691140004 (exact value)

    Raises:
        AssertionError: If any of the performance assertions fail.
        FileNotFoundError: If required data files are missing.
    """
    # Load configuration
    config = load_config()
    params = config.get('params', {})
    data_config = config.get('data', {})
    backtest_config = config.get('backtest', {})

    cerebro = bt.Cerebro(stdstats=True)

    # Load SSE 50 ETF data (SSE 50 ETF - Shanghai Stock Exchange 50 Index ETF)
    print("Loading SSE 50 ETF data...")
    df1 = load_etf_data("SSE50_ETF.csv")
    df1 = df1[df1.index >= pd.to_datetime("2011-09-20")]
    print(f"SSE 50 ETF data range: {df1.index[0]} to {df1.index[-1]}, total {len(df1)} records")
    feed1 = bt.feeds.PandasDirectData(dataname=df1)
    cerebro.adddata(feed1, name="sz")

    # Load ChiNext ETF data (ChiNext ETF - Chinese Growth Enterprise Market Index ETF)
    print("Loading ChiNext ETF data...")
    df2 = load_etf_data("ChiNext_ETF.csv")
    print(f"ChiNext ETF data range: {df2.index[0]} to {df2.index[-1]}, total {len(df2)} records")
    feed2 = bt.feeds.PandasDirectData(dataname=df2)
    cerebro.adddata(feed2, name="cy")

    # Set initial capital and commission
    cerebro.broker.setcash(backtest_config.get('initial_cash', 50000.0))
    cerebro.broker.setcommission(commission=backtest_config.get('commission', 0.0002), stocklike=True)

    # Add strategy
    cerebro.addstrategy(EtfRotationStrategy, ma_period=params.get('ma_period', 20))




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
    # Assert test results - using exact assertions from original test
    # final_value tolerance: 0.01, other indicators tolerance: 1e-6
    assert strat.bar_num == 2600, f"Expected bar_num=2600, got {strat.bar_num}"
    assert strat.buy_count == 266, f"Expected buy_count=266, got {strat.buy_count}"
    assert strat.sell_count == 129, f"Expected sell_count=129, got {strat.sell_count}"
    assert total_trades == 265, f"Expected total_trades=265, got {total_trades}"
    assert abs(sharpe_ratio - 0.5429576897026931) < 1e-6, f"Expected sharpe_ratio=0.5429576897026931, got {sharpe_ratio}"
    assert abs(annual_return - 0.16189795444232807) < 1e-6, f"Expected annual_return=0.16189795444232807, got {annual_return}"
    assert abs(max_drawdown - 0.3202798124215756) < 1e-6, f"Expected max_drawdown=0.3202798124215756, got {max_drawdown}"
    assert abs(final_value - 235146.28691140004) < 0.01, f"Expected final_value=235146.28691140004, got {final_value}"

    print("\nAll tests passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("ETF Rotation Strategy")
    print("=" * 60)
    run()
