"""
attribution_analysis.py
=======================
生成轻量绩效归因：将总收益拆分为 alpha、beta 与交易/成本贡献。
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from .metrics_engine import compute_perf_stats


def compute_attribution_analysis(
    returns: pd.Series,
    benchmark_returns: pd.Series | None = None,
    transactions: pd.DataFrame | None = None,
) -> dict[str, Any]:
    r = returns.dropna()
    if len(r) == 0:
        return {"message": "收益率为空，无法计算归因"}

    metrics = compute_perf_stats(r, benchmark_returns)
    total_return = float(metrics.get("total_return") or 0.0)
    alpha = float(metrics.get("alpha") or 0.0)
    beta = float(metrics.get("beta") or 0.0)
    info_ratio = float(metrics.get("information_ratio") or 0.0)

    commission_cost = 0.0
    turnover_drag = 0.0
    if transactions is not None and len(transactions) > 0:
        txn = transactions.copy()
        if "commission" in txn.columns:
            commission_cost = float(txn["commission"].fillna(0).sum())
        txn_count = len(txn)
        turnover_drag = round(txn_count * 0.0003, 6)

    beta_component = 0.0
    benchmark_total = 0.0
    if benchmark_returns is not None and len(benchmark_returns) > 0:
        aligned_r, aligned_b = r.align(benchmark_returns.dropna(), join="inner")
        if len(aligned_b) > 0:
            benchmark_total = float((1 + aligned_b).prod() - 1)
            beta_component = beta * benchmark_total

    # 分解口径：总收益 = 市场Beta贡献 + Alpha残差 - 换手拖累。
    # Alpha 残差必须是「未扣成本的毛残差」；若在此预先扣掉 turnover_drag，
    # 再把「换手拖累」单列成一根柱，各项之和会变成「总收益 - 2×换手拖累」。
    residual_alpha = total_return - beta_component + turnover_drag

    waterfall = [
        {"name": "总收益", "value": round(total_return, 6), "is_total": True},
        {"name": "市场Beta贡献", "value": round(beta_component, 6)},
        {"name": "Alpha残差", "value": round(residual_alpha, 6)},
        {"name": "换手拖累", "value": round(-turnover_drag, 6)},
    ]
    # commission_cost 是绝对额，与收益率的分解量纲不同，只留在 summary，不进瀑布。

    return {
        "summary": {
            "total_return": round(total_return, 6),
            "benchmark_total_return": round(benchmark_total, 6),
            "alpha": round(alpha, 6),
            "beta": round(beta, 6),
            "information_ratio": round(info_ratio, 6),
            "turnover_drag": round(turnover_drag, 6),
            "commission_cost": round(commission_cost, 2),
            "decomposition": "总收益 = 市场Beta贡献 + Alpha残差 - 换手拖累（Alpha残差为未扣成本毛残差）",
        },
        "waterfall": waterfall,
        "waterfall_chart": {
            "xAxis": {"type": "category", "data": [item["name"] for item in waterfall]},
            "yAxis": {"type": "value", "name": "收益贡献"},
            "series": [
                {
                    "type": "bar",
                    "data": [item["value"] for item in waterfall],
                }
            ],
            "tooltip": {"trigger": "axis"},
        },
    }
