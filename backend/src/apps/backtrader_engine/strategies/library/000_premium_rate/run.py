#!/usr/bin/env python
"""Convertible Bond Premium Rate Dual Moving Average Strategy Runner."""

from pathlib import Path

import backtrader as bt
import pandas as pd

# Import strategy class
from strategy_premium_rate import ExtendPandasFeed, PremiumRateCrossoverStrategy

BASE_DIR = Path(__file__).resolve().parent


import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import add_standard_analyzers, add_trade_logger, load_config, resolve_data_path, run_and_report


def load_bond_data(csv_file: str) -> pd.DataFrame:
    """Load convertible bond data"""
    df = pd.read_csv(csv_file)
    df.columns = [
        "BOND_CODE",
        "BOND_SYMBOL",
        "datetime",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "pure_bond_value",
        "convert_value",
        "pure_bond_premium_rate",
        "convert_premium_rate",
    ]

    df["datetime"] = pd.to_datetime(df["datetime"])
    df = df.set_index("datetime")
    df = df.drop(["BOND_CODE", "BOND_SYMBOL"], axis=1)
    df = df.dropna()
    df = df.astype(float)

    return df


def run():
    """Run strategy backtest"""
    config = load_config()

    # Create cerebro
    cerebro = bt.Cerebro(stdstats=True)

    # Add strategy (load parameters from config)
    params = config.get("params", {})
    cerebro.addstrategy(PremiumRateCrossoverStrategy, **params)

    # Load data
    data_config = config.get("data", {})
    symbol = data_config.get("symbol", "113013")
    print(f"Loading convertible bond data: {symbol}.csv...")
    data_path = resolve_data_path(f"{symbol}.csv")
    df = load_bond_data(str(data_path))
    print(f"Data range: {df.index[0]} to {df.index[-1]}, total {len(df)} records")

    feed = ExtendPandasFeed(dataname=df)
    cerebro.adddata(feed, name=symbol)

    # Backtest configuration
    bt_config = config.get("backtest", {})
    cerebro.broker.setcash(bt_config.get("initial_cash", 100000))
    cerebro.broker.setcommission(commission=bt_config.get("commission", 0.0003))

    add_standard_analyzers(
        cerebro, prefix="", add_total_value=False, sharpe_kwargs={"annualize": True, "riskfreerate": 0.0}
    )
    add_trade_logger(cerebro)

    # Run backtest

    # Run backtest and get results
    results = run_and_report(cerebro, prefix="", rnorm_key="rnorm100")
    strat = results["strat"]
    sharpe_ratio = results["sharpe_ratio"]
    annual_return = results["annual_return"]
    max_drawdown = results["max_drawdown"]
    total_trades = results["total_trades"]
    final_value = results["final_value"]
    # **Critical**: Identical assertions from original test file
    assert strat.bar_num == 1384, f"Expected bar_num=1384, got {strat.bar_num}"
    assert abs(final_value - 104275.87) < 0.01, f"Expected final_value=104275.87, got {final_value}"
    assert sharpe_ratio is not None, "Sharpe ratio should not be None"
    assert abs(sharpe_ratio - 0.11457095300469224) < 1e-6, (
        f"Expected sharpe_ratio=0.11457095300469224, got {sharpe_ratio}"
    )
    assert abs(annual_return - 0.733367887488441) < 1e-6, (
        f"Expected annual_return=0.733367887488441, got {annual_return}"
    )
    assert abs(max_drawdown - 17.413029757464745) < 1e-6, f"Expected max_drawdown=17.413, got {max_drawdown}"
    assert total_trades == 21, f"Expected total_trades=21, got {total_trades}"

    print("\nAll tests passed!")
    return results


if __name__ == "__main__":
    run()
