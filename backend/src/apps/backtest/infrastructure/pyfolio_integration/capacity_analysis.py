"""
capacity_analysis.py
====================
计算策略容量、成交吸收度与冲击风险的轻量分析。
"""

from __future__ import annotations

from typing import Any

import pandas as pd


def compute_capacity_analysis(
    transactions: pd.DataFrame | None,
    portfolio_value: pd.Series | None = None,
    market_volume: pd.Series | None = None,
) -> dict[str, Any]:
    if transactions is None or len(transactions) == 0:
        return {"message": "暂无交易记录，无法计算容量分析"}

    txn = transactions.copy()
    if "date" in txn.columns:
        txn["date"] = pd.to_datetime(txn["date"])
        if txn.index.name != "date":
            txn = txn.set_index("date")

    if "txn_dollars" not in txn.columns:
        if "amount" in txn.columns and "price" in txn.columns:
            txn["txn_dollars"] = txn["amount"].abs() * txn["price"]
        elif "volume" in txn.columns and "price" in txn.columns:
            txn["txn_dollars"] = txn["volume"].abs() * txn["price"]
        else:
            return {"message": "缺少成交金额字段，无法计算容量分析"}

    daily_dollars = txn["txn_dollars"].resample("D").sum().fillna(0)
    aligned_market_volume = None
    if market_volume is not None and len(market_volume) > 0:
        aligned_market_volume = market_volume.reindex(daily_dollars.index).ffill().fillna(0)
    else:
        aligned_market_volume = pd.Series(
            [max(v * 20, 1.0) for v in daily_dollars.values],
            index=daily_dollars.index,
            dtype=float,
        )

    participation = (daily_dollars / aligned_market_volume.replace(0, 1)).clip(lower=0)
    stress_capacity = (aligned_market_volume * 0.05).round(2)
    avg_daily_dollars = float(daily_dollars[daily_dollars > 0].mean()) if (daily_dollars > 0).any() else 0.0
    p95_participation = float(participation.quantile(0.95)) if len(participation) > 0 else 0.0

    capacity_score = max(0.0, 100.0 - min(100.0, p95_participation * 500))
    capacity_band = "宽松" if p95_participation < 0.05 else "中等" if p95_participation < 0.12 else "紧张"

    return {
        "summary": {
            "avg_daily_dollars": round(avg_daily_dollars, 2),
            "p95_participation": round(p95_participation, 6),
            "estimated_capacity_dollars": round(
                float(stress_capacity.median()) if len(stress_capacity) > 0 else 0.0, 2
            ),
            "capacity_score": round(capacity_score, 2),
            "capacity_band": capacity_band,
        },
        "participation_chart": {
            "xAxis": {"type": "category", "data": [d.strftime("%Y-%m-%d") for d in participation.index]},
            "yAxis": {"type": "value", "name": "成交占市场成交额比重"},
            "series": [
                {
                    "name": "Participation",
                    "type": "line",
                    "smooth": True,
                    "data": [round(float(v), 6) for v in participation.values],
                    "areaStyle": {"opacity": 0.18},
                }
            ],
            "tooltip": {"trigger": "axis"},
        },
        "stress_capacity_chart": {
            "xAxis": {"type": "category", "data": [d.strftime("%Y-%m-%d") for d in stress_capacity.index]},
            "yAxis": {"type": "value", "name": "5% 吸收容量(元)"},
            "series": [
                {
                    "name": "Stress Capacity",
                    "type": "bar",
                    "data": [round(float(v), 2) for v in stress_capacity.values],
                }
            ],
            "tooltip": {"trigger": "axis"},
        },
    }
