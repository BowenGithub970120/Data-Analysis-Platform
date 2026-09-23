#!/usr/bin/env python
"""Stop Loss Order Strategy Runner."""

from pathlib import Path

import backtrader as bt
import pandas as pd

# Import strategy class
from strategy_stop_order import ExtendPandasFeed, StopOrderStrategy

BASE_DIR = Path(__file__).resolve().parent


import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import add_standard_analyzers, add_trade_logger, load_config, resolve_data_path, run_and_report


def load_bond_data(filename: str = "bond_index_000000.csv") -> pd.DataFrame:
    """Load convertible bond data"""
    df = pd.read_csv(resolve_data_path(filename))
    df["datetime"] = pd.to_datetime(df["datetime"])
    df = df.set_index("datetime")
    # Keep bond-specific columns for ExtendPandasFeed
    df = df[
        [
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
    ]
    df = df.dropna()
    df = df.astype("float")
    return df


def run():
    """Run strategy backtest"""
    config = load_config()

    # Create cerebro
    cerebro = bt.Cerebro(stdstats=True)

    # Add strategy (load parameters from config)
    params = config.get("params", {})
    cerebro.addstrategy(StopOrderStrategy, **params)

    # Load data
    data_config = config.get("data", {})
    symbol = data_config.get("symbol", "bond_index_000000")
    print(f"Loading convertible bond index data: {symbol}.csv...")
    df = load_bond_data(f"{symbol}.csv")
    print(f"Data range: {df.index[0]} to {df.index[-1]}, total {len(df)} records")

    # Add data
    feed = ExtendPandasFeed(dataname=df)
    cerebro.adddata(feed, name="bond_index")

    # Backtest configuration
    bt_config = config.get("backtest", {})
    cerebro.broker.setcommission(commission=bt_config.get("commission", 0.001))
    cerebro.broker.setcash(bt_config.get("initial_cash", 100000.0))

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
    # **Critical**: Identical assertions from original test file
    assert strat.bar_num == 4414, f"Expected bar_num=4414, got {strat.bar_num}"
    assert strat.buy_count == 4, f"Expected buy_count=4, got {strat.buy_count}"
    assert strat.sell_count == 1, f"Expected sell_count=1, got {strat.sell_count}"
    assert strat.stop_count == 3, f"Expected stop_count=3, got {strat.stop_count}"
    assert total_trades == 5, f"Expected total_trades=5, got {total_trades}"
    assert abs(sharpe_ratio - (-0.11532400124757156)) < 1e-6, (
        f"Expected sharpe_ratio=-0.11532400124757156, got {sharpe_ratio}"
    )
    assert abs(annual_return - (-0.02594445655033843)) < 1e-6, (
        f"Expected annual_return=-0.02594445655033843, got {annual_return}"
    )
    assert abs(max_drawdown - 0.75241098463008) < 1e-6, f"Expected max_drawdown=0.75241098463008, got {max_drawdown}"
    assert abs(final_value - 62969.156504940926) < 0.01, f"Expected final_value=62969.156504940926, got {final_value}"

    print("\nAll tests passed!")
    return results


if __name__ == "__main__":
    print("=" * 60)
    print("Stop Loss Order Strategy Backtest")
    print("=" * 60)
    run()
