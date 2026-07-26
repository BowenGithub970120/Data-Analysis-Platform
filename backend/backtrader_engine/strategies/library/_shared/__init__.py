"""Shared utilities for library run.py boilerplate elimination.

All 116 run.py files share ~120-160 lines of identical boilerplate.
This package provides reusable functions so each run.py shrinks to
~50-80 lines while remaining independently executable.
"""

from .config_loader import load_config
from .data_resolver import resolve_data_path
from .cerebro_setup import create_cerebro, add_standard_analyzers, add_trade_logger
from .result_reporter import run_and_report

__all__ = [
    "load_config",
    "resolve_data_path",
    "create_cerebro",
    "add_standard_analyzers",
    "add_trade_logger",
    "run_and_report",
]
