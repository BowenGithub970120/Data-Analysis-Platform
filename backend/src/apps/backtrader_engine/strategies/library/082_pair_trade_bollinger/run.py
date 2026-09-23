#!/usr/bin/env python
"""Run script for Pair Trade Bollinger Strategy."""

import datetime
from pathlib import Path

import backtrader as bt
from strategy_pair_trade_bollinger import PairTradeBollingerStrategy, load_config

BASE_DIR = Path(__file__).resolve().parent


import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import add_trade_logger, resolve_data_path, run_and_report


def run():
    """Run a backtest of the Pair Trade Bollinger strategy.

    This test function sets up and executes a complete backtest using historical
    data for two assets (ORCL and NVDA) to validate the Pair Trade Bollinger
    strategy implementation. It verifies that the strategy produces expected
    results for key performance metrics.

    Test Setup:
        - Initial capital: $100,000
        - Commission: 0.1% per trade
        - Data period: 2010-01-01 to 2014-12-31
        - Assets: Oracle (ORCL) and NVIDIA (NVDA)
        - Strategy parameters: lookback=20, entry_zscore=1.5, exit_zscore=0.2, stake=10

    Analyzers:
        - Sharpe Ratio: Risk-adjusted return metric
        - Returns: Annualized normalized returns
        - DrawDown: Maximum drawdown analysis

    Assertions:
        - bar_num equals 1257
        - final_value equals 99877.16 (within 0.01 tolerance)
        - sharpe_ratio equals -1.4903824617023596 (within 1e-6 tolerance)
        - annual_return equals -0.00024639413813618824 (within 1e-6 tolerance)
        - max_drawdown equals 0.14492238860330459 (within 1e-6 tolerance)

    Raises:
        AssertionError: If any of the expected values do not match within tolerance.
        FileNotFoundError: If the required data files cannot be located.
    """
    # Load configuration
    config = load_config()
    backtest_config = config.get("backtest", {})

    cerebro = bt.Cerebro()

    # Load two data sources (using same data but different time periods to simulate pairs)
    data_path = resolve_data_path("orcl-1995-2014.txt")

    data0 = bt.feeds.GenericCSVData(
        dataname=str(data_path),
        dtformat="%Y-%m-%d",
        datetime=0,
        open=1,
        high=2,
        low=3,
        close=4,
        volume=5,
        openinterest=-1,
        fromdate=datetime.datetime(2010, 1, 1),
        todate=datetime.datetime(2014, 12, 31),
    )
    data_path_1 = resolve_data_path("nvda-1999-2014.txt")
    data1 = bt.feeds.GenericCSVData(
        dataname=str(data_path_1),
        dtformat="%Y-%m-%d",
        datetime=0,
        open=1,
        high=2,
        low=3,
        close=4,
        volume=5,
        openinterest=-1,
        fromdate=datetime.datetime(2010, 1, 1),
        todate=datetime.datetime(2014, 12, 31),
    )

    cerebro.adddata(data0, name="asset0")
    cerebro.adddata(data1, name="asset1")
    cerebro.addstrategy(PairTradeBollingerStrategy)

    cerebro.broker.setcash(backtest_config.get("initial_cash", 100000))
    cerebro.broker.setcommission(commission=backtest_config.get("commission", 0.001))
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe", riskfreerate=0.0)
    cerebro.addanalyzer(bt.analyzers.Returns, _name="returns")
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name="drawdown")
    add_trade_logger(cerebro)

    # Run backtest and get results
    results = run_and_report(cerebro, prefix="", rnorm_key="rnorm")
    strat = results["strat"]
    sharpe_ratio = results["sharpe_ratio"]
    annual_return = results["annual_return"]
    max_drawdown = results["max_drawdown"]
    final_value = results["final_value"]
    assert strat.bar_num == 1257, f"Expected bar_num=1257, got {strat.bar_num}"
    # final_value tolerance: 0.01, other metrics tolerance: 1e-6
    assert abs(final_value - 99877.16) < 0.01, f"Expected final_value=99877.16, got {final_value}"
    assert abs(sharpe_ratio - (-1.4903824617023596)) < 1e-6, (
        f"Expected sharpe_ratio=-1.4903824617023596, got {sharpe_ratio}"
    )
    assert abs(annual_return - (-0.00024639413813618824)) < 1e-6, (
        f"Expected annual_return=-0.00024639413813618824, got {annual_return}"
    )
    assert abs(max_drawdown - 0.14492238860330459) < 1e-6, (
        f"Expected max_drawdown=0.14492238860330459, got {max_drawdown}"
    )

    print("\nAll tests passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("Pair Trade Bollinger Strategy Backtest")
    print("=" * 60)
    run()
