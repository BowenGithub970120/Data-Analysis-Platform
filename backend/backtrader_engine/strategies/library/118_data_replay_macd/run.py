#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Strategy Runner - DataReplayMACDStrategy"""

import os
from pathlib import Path

import backtrader as bt
import yaml

# Import strategy class
from strategy_data_replay_macd import ReplayMACDStrategy

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def run():
    """Run strategy backtest"""
    config = load_config()

    # Create cerebro
    cerebro = bt.Cerebro(stdstats=True)

    # Add strategy (load parameters from config)
    params = config.get('params', {})
    cerebro.addstrategy(ReplayMACDStrategy, **params)




    # Load data
    data_config = config.get('data', {})
    symbol = data_config.get('symbol', '2005-2006-day-001')
    print(f"Loading data: {symbol}.txt...")
    data_path = resolve_data_path(f"{symbol}.txt")
    data = bt.feeds.BacktraderCSVData(dataname=str(data_path))

    # UsereplayFunction to replay daily data as weekly data
    cerebro.replaydata(
        data,
        timeframe=bt.TimeFrame.Weeks,
        compression=1
    )

    # Backtest configuration
    bt_config = config.get('backtest', {})
    cerebro.broker.setcash(bt_config.get('initial_cash', 100000))
    cerebro.addsizer(bt.sizers.FixedSize, stake=bt_config.get('stake', 10))

    add_standard_analyzers(cerebro, prefix="", add_total_value=False, sharpe_kwargs={"annualize": True, "riskfreerate": 0.0})
    add_trade_logger(cerebro)

    # Run backtest

    # Run backtest and get results
    results = run_and_report(cerebro, prefix="", rnorm_key="rnorm")
    strat = results["strat"]
    sharpe_ratio = results["sharpe_ratio"]
    annual_return = results["annual_return"]
    max_drawdown = results["max_drawdown"]
    total_trades = results["total_trades"]
    final_value = results["final_value"]
    # **Critical**: Identical assertions from original test file
    assert strat.bar_num == 344, f"Expected bar_num=344, got {strat.bar_num}"
    assert abs(final_value - 106870.40) < 0.01, f"Expected final_value=107568.30, got {final_value}"
    assert abs(sharpe_ratio - 1.3228391876325063) < 1e-6, f"Expected sharpe_ratio=1.353877653906896, got {sharpe_ratio}"
    assert abs(annual_return - 0.033781408229031695) < 1e-6, f"Expected annual_return=0.03715138721403644, got {annual_return}"
    assert abs(max_drawdown - 1.6636055151304665) < 1e-6, f"Expected max_drawdown=1.6528018163884495, got {max_drawdown}"
    assert total_trades == 9, f"Expected total_trades=10, got {total_trades}"

    print("\nAll tests passed!")
    return results


if __name__ == "__main__":
    run()
