"""Unified Cerebro setup, analyzer attachment, and TradeLogger configuration.

Replaces ~40 lines of boilerplate: Cerebro creation, broker setup,
analyzer attachment, and TradeLogger observer.
"""

from __future__ import annotations

import os
from typing import Any

import backtrader as bt


def create_cerebro(
    config: dict[str, Any] | None = None,
    *,
    stdstats: bool = True,
) -> bt.Cerebro:
    """Create and configure a Cerebro instance with broker settings from config.

    Args:
        config: Configuration dict (typically from load_config()).
            Reads ``backtest.initial_cash`` (default 100000) and
            ``backtest.commission`` (default 0.001).
        stdstats: Passed to bt.Cerebro(stdstats=...).

    Returns:
        A configured bt.Cerebro instance with broker cash and commission set.
    """
    cerebro = bt.Cerebro(stdstats=stdstats)

    if config:
        bt_cfg = config.get("backtest", {})
        cerebro.broker.setcash(bt_cfg.get("initial_cash", 100000))
        cerebro.broker.setcommission(
            commission=bt_cfg.get("commission", 0.001)
        )

    return cerebro


def add_standard_analyzers(
    cerebro: bt.Cerebro,
    *,
    prefix: str = "",
    add_total_value: bool = True,
    sharpe_kwargs: dict[str, Any] | None = None,
) -> None:
    """Add standard analyzers to Cerebro.

    Adds: SharpeRatio, Returns, DrawDown, TradeAnalyzer, and optionally TotalValue.
    Analyzer names are constructed as ``{prefix}{base_name}``.

    Args:
        cerebro: The Cerebro instance to add analyzers to.
        prefix: Name prefix for analyzers (e.g. ``"my_"`` → ``my_sharpe``).
            Empty string for unprefixed names (``sharpe``, ``returns``, etc.).
        add_total_value: Whether to add TotalValue analyzer.
        sharpe_kwargs: Extra kwargs for SharpeRatio (e.g.
            ``{"annualize": True, "riskfreerate": 0.0}``).
    """
    skwargs = sharpe_kwargs or {}

    cerebro.addanalyzer(
        bt.analyzers.SharpeRatio, _name=f"{prefix}sharpe", **skwargs
    )
    cerebro.addanalyzer(bt.analyzers.Returns, _name=f"{prefix}returns")
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name=f"{prefix}drawdown")
    cerebro.addanalyzer(
        bt.analyzers.TradeAnalyzer, _name=f"{prefix}trades"
    )
    if add_total_value:
        cerebro.addanalyzer(
            bt.analyzers.TotalValue, _name=f"{prefix}value"
        )


def add_trade_logger(
    cerebro: bt.Cerebro,
    *,
    log_dir: str | None = None,
) -> None:
    """Add TradeLogger observer to Cerebro.

    Automatically resolves log_dir relative to the caller's directory
    (via inspect.stack()), falling back to CWD if detection fails.

    Args:
        cerebro: The Cerebro instance.
        log_dir: Explicit log directory. If None, auto-detected from caller.
    """
    if log_dir is None:
        # Auto-detect caller directory for log output
        import inspect
        from pathlib import Path
        for frame_info in inspect.stack():
            caller_file = frame_info.filename
            caller_path = Path(caller_file).resolve()
            if "_shared" not in str(caller_path):
                log_dir = os.path.join(str(caller_path.parent), "logs")
                break
        else:
            log_dir = os.path.join(os.getcwd(), "logs")

    cerebro.addobserver(
        bt.observers.TradeLogger,
        log_orders=True,
        log_trades=True,
        log_positions=True,
        log_data=True,
        log_indicators=True,
        log_dir=log_dir,
        log_file_enabled=True,
        file_format="log",
    )
