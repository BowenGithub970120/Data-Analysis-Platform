"""
round_trip_analysis.py
======================
根据买卖成交记录粗略重建 round trip，并输出胜率/持有期/盈亏分布。
"""

from __future__ import annotations

from typing import Any

import pandas as pd


def compute_round_trip_analysis(transactions: pd.DataFrame | None) -> dict[str, Any]:
    if transactions is None or len(transactions) == 0:
        return {"message": "暂无交易记录，无法计算 Round Trip"}

    txn = transactions.copy()
    if "date" in txn.columns:
        txn["date"] = pd.to_datetime(txn["date"])
    elif txn.index.name == "date":
        txn = txn.reset_index()
        txn["date"] = pd.to_datetime(txn["date"])
    else:
        return {"message": "交易记录缺少 date 字段"}

    required = {"side", "price"}
    if not required.issubset(set(txn.columns)):
        return {"message": "交易记录缺少 side/price 字段"}

    qty_col = "amount" if "amount" in txn.columns else "volume" if "volume" in txn.columns else None
    if qty_col is None:
        return {"message": "交易记录缺少 amount/volume 字段"}

    txn = txn.sort_values("date")
    if "symbol" not in txn.columns:
        txn["symbol"] = "PORTFOLIO"

    trips = []
    for symbol, group in txn.groupby("symbol"):
        long_stack: list[dict[str, Any]] = []
        for _, row in group.iterrows():
            qty = abs(float(row[qty_col] or 0))
            if qty <= 0:
                continue
            side = str(row["side"]).lower()
            price = float(row["price"])
            date = pd.to_datetime(row["date"])

            if side == "buy":
                long_stack.append({"qty": qty, "price": price, "date": date})
                continue

            if side != "sell":
                continue

            remaining = qty
            while remaining > 0 and long_stack:
                head = long_stack[0]
                matched = min(remaining, float(head["qty"]))
                pnl = (price - float(head["price"])) * matched
                holding_days = (date - pd.to_datetime(head["date"])).days
                trips.append(
                    {
                        "symbol": symbol,
                        "entry_date": pd.to_datetime(head["date"]).strftime("%Y-%m-%d"),
                        "exit_date": date.strftime("%Y-%m-%d"),
                        "entry_price": round(float(head["price"]), 4),
                        "exit_price": round(price, 4),
                        "quantity": round(matched, 4),
                        "pnl": round(pnl, 4),
                        "holding_days": max(holding_days, 0),
                    }
                )
                head["qty"] = float(head["qty"]) - matched
                remaining -= matched
                if float(head["qty"]) <= 1e-12:
                    long_stack.pop(0)

    trips_df = pd.DataFrame(trips)
    if trips_df.empty:
        return {"message": "未匹配到可闭合的 Round Trip"}

    win_rate = float((trips_df["pnl"] > 0).mean())
    avg_holding = float(trips_df["holding_days"].mean())
    avg_pnl = float(trips_df["pnl"].mean())

    return {
        "summary": {
            "round_trip_count": int(len(trips_df)),
            "win_rate": round(win_rate, 6),
            "avg_holding_days": round(avg_holding, 2),
            "avg_pnl": round(avg_pnl, 4),
        },
        "trips": trips_df.to_dict(orient="records"),
        "holding_days_chart": {
            "xAxis": {"type": "category", "data": [str(i + 1) for i in range(len(trips_df))]},
            "yAxis": {"type": "value", "name": "持有天数"},
            "series": [
                {
                    "type": "bar",
                    "data": [int(v) for v in trips_df["holding_days"].tolist()],
                }
            ],
            "tooltip": {"trigger": "axis"},
        },
        "pnl_scatter": {
            "xAxis": {"type": "category", "data": trips_df["exit_date"].tolist()},
            "yAxis": {"type": "value", "name": "Round Trip PnL"},
            "series": [
                {
                    "type": "scatter",
                    "data": [round(float(v), 4) for v in trips_df["pnl"].tolist()],
                    "symbolSize": 10,
                }
            ],
            "tooltip": {"trigger": "item"},
        },
    }
