#!/usr/bin/env python
"""Strategy Runner - Ultimate OscillatorIndicatorStrategy"""

import datetime
from pathlib import Path

import backtrader as bt

# Import strategy class
from strategy_ultimate_oscillator import UltimateOscillatorStrategy

BASE_DIR = Path(__file__).resolve().parent


import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import add_standard_analyzers, add_trade_logger, load_config, resolve_data_path, run_and_report


def run():
    """Run strategy backtest"""
    config = load_config()

    # Create cerebro
    cerebro = bt.Cerebro()

    # Add strategy (load parameters from config)
    params = config.get("params", {})
    cerebro.addstrategy(UltimateOscillatorStrategy, **params)

    # Load data
    data_config = config.get("data", {})
    symbol = data_config.get("symbol", "ORCL")
    print(f"Loading data: {symbol}...")
    data_path = resolve_data_path("orcl-1995-2014.txt")
    data = bt.feeds.GenericCSVData(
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
    cerebro.adddata(data)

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
    assert strat.bar_num == 1229, f"Expected bar_num=1229, got {strat.bar_num}"
    assert abs(final_value - 100199.75) < 0.01, f"Expected final_value=100199.75, got {final_value}"
    assert abs(sharpe_ratio - (2.2256344725800337)) < 1e-6, (
        f"Expected sharpe_ratio=2.2256344725800337, got {sharpe_ratio}"
    )
    assert abs(annual_return - (0.0004001266459915534)) < 1e-6, (
        f"Expected annual_return=0.0004001266459915534, got {annual_return}"
    )
    assert abs(max_drawdown - 0.06371267726839967) < 1e-6, (
        f"Expected max_drawdown=0.06371267726839967, got {max_drawdown}"
    )

    print("\nAll tests passed!")
    return results


if __name__ == "__main__":
    run()
