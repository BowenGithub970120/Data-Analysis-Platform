#!/usr/bin/env python
"""Strategy Runner - Sunrise Volatility ExpansionStrategy"""

import datetime
from pathlib import Path

import backtrader as bt

# Import strategy class
from strategy_sunrise_ema_crossover import SunriseVolatilityExpansionStrategy

BASE_DIR = Path(__file__).resolve().parent


import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import add_standard_analyzers, add_trade_logger, load_config, resolve_data_path, run_and_report


def run():
    """Run strategy backtest"""
    config = load_config()

    # Create cerebro
    cerebro = bt.Cerebro(stdstats=True)

    # Add strategy (load parameters from config)
    params = config.get("params", {})
    cerebro.addstrategy(SunriseVolatilityExpansionStrategy, **params)

    # Load data
    data_config = config.get("data", {})
    symbol = data_config.get("symbol", "XAUUSD")
    print(f"Loading data: {symbol}...")
    data_path = resolve_data_path("XAUUSD_5m_5Yea.csv")

    # XAUUSD CSV format: Date,Time,Open,High,Low,Close,Volume
    # Date format: 20200821, Time format: 00:00:00
    data = bt.feeds.GenericCSVData(
        dataname=str(data_path),
        dtformat="%Y%m%d",
        tmformat="%H:%M:%S",
        datetime=0,
        time=1,
        open=2,
        high=3,
        low=4,
        close=5,
        volume=6,
        openinterest=-1,
        fromdate=datetime.datetime(2024, 6, 1),
        todate=datetime.datetime(2025, 6, 30),
    )
    cerebro.adddata(data)
    print(f"Data loaded from {datetime.datetime(2024, 6, 1)} to {datetime.datetime(2025, 6, 30)}")

    # Backtest configuration
    bt_config = config.get("backtest", {})
    cerebro.broker.setcash(bt_config.get("initial_cash", 100000))
    cerebro.broker.setcommission(commission=bt_config.get("commission", 0.001))

    add_standard_analyzers(cerebro, prefix="", add_total_value=False)
    add_trade_logger(cerebro)

    # Run backtest

    # Run backtest and get results
    results = run_and_report(cerebro, prefix="", rnorm_key="rnorm")
    strat = results["strat"]
    sharpe_ratio = results["sharpe_ratio"]
    annual_return = results["annual_return"]
    max_drawdown = results["max_drawdown"]
    final_value = results["final_value"]
    # **Critical**: Identical assertions from original test file
    # final_value tolerance: 0.01, other metrics tolerance: 1e-6
    assert strat.bar_num == 76055, f"Expected bar_num=76055, got {strat.bar_num}"
    assert abs(final_value - 99780.54) < 0.01, f"Expected final_value=99780.54, got {final_value}"
    assert abs(sharpe_ratio - (-0.058262402599915615)) < 1e-6, (
        f"Expected sharpe_ratio=-0.058262402599915615, got {sharpe_ratio}"
    )
    assert abs(annual_return - (-0.0016463951849173732)) < 1e-6, (
        f"Expected annual_return=-0.0016463951849173732, got {annual_return}"
    )
    assert abs(max_drawdown - 2.169140984136156) < 1e-6, f"Expected max_drawdown=2.169140984136156, got {max_drawdown}"

    print("\nAll tests passed!")
    return results


if __name__ == "__main__":
    run()
