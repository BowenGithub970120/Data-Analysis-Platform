#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Multi-Asset Simple Moving Average Strategy Runner."""

import os
from pathlib import Path

import backtrader as bt
import pandas as pd
import yaml

# Import strategy class
from strategy_simple_ma_multi_data import ExtendPandasFeed, SimpleMAMultiDataStrategy

BASE_DIR = Path(__file__).resolve().parent



import sys

# Shared utilities (replaces ~100 lines of boilerplate)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _shared import load_config, resolve_data_path, add_standard_analyzers, add_trade_logger, run_and_report

def load_index_data(csv_file):
    """Load index data"""
    df = pd.read_csv(csv_file)
    df["datetime"] = pd.to_datetime(df["datetime"])
    df = df.set_index("datetime")
    df = df.dropna()
    df = df.astype(float)
    return df


def load_bond_data_multi(csv_file, max_bonds=100):
    """Load multiple convertible bond data"""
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

    # Get unique convertible bond codes
    bond_codes = df["BOND_CODE"].unique()[:max_bonds]

    result = {}
    for code in bond_codes:
        bond_df = df[df["BOND_CODE"] == code].copy()
        bond_df["datetime"] = pd.to_datetime(bond_df["datetime"])
        bond_df = bond_df.set_index("datetime")
        bond_df = bond_df.drop(["BOND_CODE", "BOND_SYMBOL"], axis=1)
        bond_df = bond_df.dropna()
        bond_df = bond_df.astype(float)

        # Only keep convertible bonds with sufficient data (at least 60 trading days)
        if len(bond_df) >= 60:
            result[str(code)] = bond_df

    return result


def run(max_bonds=30):
    """Run strategy backtest"""
    config = load_config()

    # Create cerebro
    cerebro = bt.Cerebro(stdstats=True)

    # Add strategy (load parameters from config)
    params = config.get('params', {})
    cerebro.addstrategy(SimpleMAMultiDataStrategy, **params)




    # Load index data（for time alignment）
    print("Loading index data...")
    index_file = resolve_data_path("bond_index_000000.csv")
    index_df = load_index_data(index_file)
    index_feed = ExtendPandasFeed(dataname=index_df)
    cerebro.adddata(index_feed, name="index")

    # Load convertible bond data
    print("Loading convertible bond data...")
    bond_file = resolve_data_path("bond_merged_all_data.csv")
    bond_data_dict = load_bond_data_multi(bond_file, max_bonds=max_bonds)

    print(f"Loaded {len(bond_data_dict)} convertible bond data files")

    for bond_code, bond_df in bond_data_dict.items():
        feed = ExtendPandasFeed(dataname=bond_df)
        cerebro.adddata(feed, name=bond_code)

    # Backtest configuration
    bt_config = config.get('backtest', {})
    cerebro.broker.setcash(bt_config.get('initial_cash', 10000000.0))
    cerebro.broker.setcommission(commission=bt_config.get('commission', 0.0002), stocklike=True)

    add_standard_analyzers(cerebro, prefix="", add_total_value=True)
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
    assert len(bond_data_dict) == 30, f"Expected bonds_loaded=30, got {len(bond_data_dict)}"
    assert strat.bar_num == 4434, f"Expected bar_num=4434, got {strat.bar_num}"
    assert strat.buy_count == 463, f"Expected buy_count=463, got {strat.buy_count}"
    assert strat.sell_count == 450, f"Expected sell_count=450, got {strat.sell_count}"
    assert total_trades == 460, f"Expected total_trades=460, got {total_trades}"
    assert abs(sharpe_ratio - 0.1920060395982071) < 1e-6, f"Expected sharpe_ratio=0.1920060395982071, got {sharpe_ratio}"
    assert abs(max_drawdown - 17.7630) < 0.01, f"Expected max_drawdown=17.7630%, got {max_drawdown}"
    assert abs(final_value - 14535803.03) < 1.0, f"Expected final_value=14535803.03, got {final_value}"

    print("\nAll tests passed!")
    return results


if __name__ == "__main__":
    print("=" * 60)
    print("Multi-data Simple MA Strategy Backtest")
    print("=" * 60)
    run(max_bonds=30)
