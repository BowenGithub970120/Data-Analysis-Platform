"""
turnover_calc.py
================
计算投资组合换手率和交易成本分析。
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def compute_turnover(
    transactions: pd.DataFrame,
    portfolio_value: pd.Series | None = None,
) -> dict[str, Any]:
    """
    计算换手率统计。

    参数
    ----
    transactions : pd.DataFrame
        交易记录，需含 date/amount/price/side 列
        或含 txn_dollars（成交金额）列
    portfolio_value : pd.Series, optional
        每日组合市值（用于换手率百分比计算）

    返回
    ----
    dict：包含以下键：
      daily_turnover   - 每日换手率列表（ECharts 折线图）
      monthly_turnover - 月度换手率
      avg_turnover     - 平均日换手率
      total_commission - 累计交易成本
    """
    if transactions is None or len(transactions) == 0:
        return {"message": "暂无交易记录"}

    txn = transactions.copy()

    # 统一日期列
    if "date" in txn.columns:
        txn["date"] = pd.to_datetime(txn["date"])
        txn = txn.set_index("date") if txn.index.name != "date" else txn

    # 计算交易金额
    if "txn_dollars" not in txn.columns:
        if "amount" in txn.columns and "price" in txn.columns:
            txn["txn_dollars"] = txn["amount"].abs() * txn["price"]
        elif "volume" in txn.columns and "price" in txn.columns:
            txn["txn_dollars"] = txn["volume"].abs() * txn["price"]
        else:
            return {"message": "交易记录缺少金额字段（txn_dollars/amount*price/volume*price）"}

    # 每日交易量汇总
    daily_txn = txn["txn_dollars"].resample("D").sum().fillna(0)

    result: dict[str, Any] = {}

    # 若有组合市值，计算换手率百分比
    if portfolio_value is not None and len(portfolio_value) > 0:
        pv = portfolio_value.reindex(daily_txn.index).fillna(method="ffill").fillna(1)
        daily_to = (daily_txn / pv).replace([np.inf, -np.inf], 0)

        avg_to = float(daily_to[daily_to > 0].mean()) if (daily_to > 0).any() else 0
        result["avg_turnover"] = round(avg_to, 6)

        dates = [d.strftime("%Y-%m-%d") for d in daily_to.index]
        result["daily_turnover"] = {
            "xAxis": {"type": "category", "data": dates},
            "yAxis": {"type": "value", "name": "日换手率"},
            "series": [
                {
                    "name": "日换手率",
                    "type": "bar",
                    "data": [round(float(v), 4) for v in daily_to.values],
                    "itemStyle": {"color": "#ed8936"},
                }
            ],
            "tooltip": {"trigger": "axis"},
        }

        # 聚合为月度换手率
        monthly_to = daily_to.resample("M").sum()
        result["monthly_turnover"] = {
            "xAxis": {"type": "category", "data": [d.strftime("%Y-%m") for d in monthly_to.index]},
            "yAxis": {"type": "value", "name": "月换手率"},
            "series": [
                {
                    "name": "月换手率",
                    "type": "bar",
                    "data": [round(float(v), 4) for v in monthly_to.values],
                }
            ],
        }
    else:
        # 无组合市值，只返回交易金额
        result["daily_volume"] = {
            "xAxis": {"type": "category", "data": [d.strftime("%Y-%m-%d") for d in daily_txn.index]},
            "yAxis": {"type": "value", "name": "交易金额(元)"},
            "series": [{"name": "成交额", "type": "bar", "data": [round(float(v), 2) for v in daily_txn.values]}],
        }

    # 累计交易成本
    if "commission" in txn.columns:
        result["total_commission"] = round(float(txn["commission"].sum()), 2)
    else:
        # 估算（按 0.15% 双向）
        result["total_commission"] = round(float(txn["txn_dollars"].sum() * 0.0015), 2)

    return result
