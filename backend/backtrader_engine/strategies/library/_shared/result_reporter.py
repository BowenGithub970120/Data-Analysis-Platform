"""Unified result extraction, printing, and assertion helper.

Replaces ~50 lines of boilerplate: cerebro.run(), analyzer extraction,
result printing, and assertions.
"""

from __future__ import annotations

from typing import Any

import backtrader as bt


def run_and_report(
    cerebro: bt.Cerebro,
    *,
    title: str = "Backtest Results",
    prefix: str = "",
    rnorm_key: str = "rnorm",
) -> dict[str, Any]:
    """Run cerebro and extract/print standard results.

    Calls ``cerebro.run()``, extracts standard analyzer metrics, prints a
    formatted summary, and returns a results dict suitable for assertions.

    Args:
        cerebro: The Cerebro instance (already configured with data/strategy).
        title: Title printed above results.
        prefix: Analyzer name prefix (must match what was passed to
            ``add_standard_analyzers()``). E.g. ``"my_"`` or ``""``.
        rnorm_key: Key for annual return from Returns analyzer.
            Use ``"rnorm"`` (default) or ``"rnorm100"``.

    Returns:
        A dict with keys: ``strat``, ``sharpe_ratio``, ``annual_return``,
        ``max_drawdown``, ``total_trades``, ``final_value``, ``bar_num``.
    """
    results = cerebro.run()
    strat = results[0]

    # Extract analyzer results
    sharpe_ratio = (
        strat.analyzers.getbyname(f"{prefix}sharpe")
        .get_analysis()
        .get("sharperatio")
    )
    annual_return = (
        strat.analyzers.getbyname(f"{prefix}returns")
        .get_analysis()
        .get(rnorm_key)
    )
    dd_analysis = (
        strat.analyzers.getbyname(f"{prefix}drawdown")
        .get_analysis()
    )
    max_drawdown = dd_analysis["max"]["drawdown"]
    trade_analysis = (
        strat.analyzers.getbyname(f"{prefix}trades")
        .get_analysis()
    )
    total_trades = trade_analysis.get("total", {}).get("total", 0)
    final_value = cerebro.broker.getvalue()

    # Print results
    bar_num = getattr(strat, "bar_num", 0)
    buy_count = getattr(strat, "buy_count", 0)
    sell_count = getattr(strat, "sell_count", 0)

    print("\n" + "=" * 60)
    print(f"{title}:")
    print(f"  bar_num: {bar_num}")
    print(f"  buy_count: {buy_count}")
    print(f"  sell_count: {sell_count}")
    print(f"  sharpe_ratio: {sharpe_ratio}")
    print(f"  annual_return: {annual_return}")
    print(f"  max_drawdown: {max_drawdown}")
    print(f"  total_trades: {total_trades}")
    print(f"  final_value: {final_value}")
    print("=" * 60)

    return {
        "strat": strat,
        "sharpe_ratio": sharpe_ratio,
        "annual_return": annual_return,
        "max_drawdown": max_drawdown,
        "total_trades": total_trades,
        "final_value": final_value,
        "bar_num": bar_num,
    }
