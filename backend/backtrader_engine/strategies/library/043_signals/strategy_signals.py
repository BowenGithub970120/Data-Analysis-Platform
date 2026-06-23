#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Signals Strategy.

Reference: backtrader-master2/samples/signals-strategy/signals-strategy.py
Uses cerebro.add_signal() for indicator-based trading without writing a Strategy class.
"""
from __future__ import absolute_import, division, print_function, unicode_literals

from pathlib import Path
from typing import Any

import backtrader as bt
import yaml


class SMACloseSignal(bt.Indicator):
    """Simple Moving Average close-price signal indicator."""

    lines = ('signal',)
    params = (('period', 30),)

    def __init__(self):
        sma = bt.indicators.SMA(self.data, period=self.p.period)
        self.lines.signal = self.data.close - sma


def load_config(config_path=None):
    """Load configuration from YAML file."""
    if config_path is None:
        config_path = Path(__file__).parent / 'config.yaml'

    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def get_strategy_params(config=None):
    """Get strategy parameters from config."""
    if config is None:
        config = load_config()
    return config.get('params', {})


def run_signals_strategy(config: dict[str, Any] = None):
    """Build a Cerebro instance using signal-based execution."""
    if config is None:
        config = load_config()

    params = config.get('params', {})
    backtest_config = config.get('backtest', {})

    cerebro = bt.Cerebro(stdstats=True)
    cerebro.broker.setcash(backtest_config.get('initial_cash', 50000.0))
    cerebro.broker.setcommission(backtest_config.get('commission', 0.001))
    cerebro.add_signal(bt.SIGNAL_LONG, SMACloseSignal, period=params.get('period', 30))
    return cerebro


if __name__ == "__main__":
    config = load_config()
    cerebro = run_signals_strategy(config)
    print(f"Signal params: {get_strategy_params(config)}")
