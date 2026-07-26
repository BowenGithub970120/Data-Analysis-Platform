"""
factor_engine/analysis/cost_analysis.py
========================================
实盘可行性评估模块

提供四种分析维度：
1. calc_turnover           — 换手率统计（复用 Alphalens 的 quantile turnover）
2. calc_net_returns        — 净收益 = 毛收益 - 交易成本
3. estimate_capacity       — 策略容量估算（基于换手率 + 市场冲击模型）
4. optimize_rebalance_freq — 调仓频率优化（日度/周度/月度收益-成本权衡）

调用方负责提供 turnover_series / icir 等原始数据，
本模块只做纯计算逻辑。
"""

from __future__ import annotations

import math
from typing import Any

# ── 1. 换手率统计 ────────────────────────────────────────────────────────────


def calc_turnover(
    turnover_series: list[float],
    rebalance_freq: str = "monthly",
) -> dict[str, Any]:
    """
    根据每期换手率序列和调仓频率，计算年化换手率及统计指标。

    Parameters
    ----------
    turnover_series : 每期换手率（0-1 范围）
    rebalance_freq  : 调仓频率 daily / weekly / monthly

    Returns
    -------
    dict 包含：
        avg_turnover       — 平均单期换手率
        annualized_turnover — 年化换手率
        turnover_series    — 原始序列（截断至 100 点）
        rebalance_freq     — 调仓频率
    """
    if not turnover_series:
        return {
            "avg_turnover": 0.0,
            "annualized_turnover": 0.0,
            "turnover_series": [],
            "rebalance_freq": rebalance_freq,
        }

    vals = [float(v) for v in turnover_series if v is not None and math.isfinite(v)]
    if not vals:
        return {
            "avg_turnover": 0.0,
            "annualized_turnover": 0.0,
            "turnover_series": [],
            "rebalance_freq": rebalance_freq,
        }

    avg = sum(vals) / len(vals)
    freq_multiplier = {"daily": 250, "weekly": 52, "monthly": 12}.get(rebalance_freq, 12)
    annualized = avg * freq_multiplier

    return {
        "avg_turnover": round(avg, 6),
        "annualized_turnover": round(annualized, 4),
        "turnover_series": vals[:100],
        "rebalance_freq": rebalance_freq,
    }


# ── 2. 净收益计算 ────────────────────────────────────────────────────────────


def calc_net_returns(
    gross_return_annualized: float,
    turnover_annualized: float,
    commission: float = 0.0003,
    slippage: float = 0.001,
) -> dict[str, Any]:
    """
    计算扣费后净收益。

    成本模型：
        年化成本 = (手续费 + 滑点) × 2（买卖双向）× 年化换手率
        净收益   = 毛收益 - 年化成本

    Parameters
    ----------
    gross_return_annualized : 年化毛收益
    turnover_annualized     : 年化换手率
    commission             : 单边手续费率
    slippage               : 单边滑点率

    Returns
    -------
    dict 包含：
        gross_return   — 年化毛收益
        net_return     — 年化净收益
        annual_cost    — 年化成本
        cost_ratio     — 成本占比（成本/毛收益）
        commission     — 手续费
        slippage       — 滑点
    """
    cost_per_turn = commission + slippage
    annual_cost = cost_per_turn * 2 * turnover_annualized
    net_return = gross_return_annualized - annual_cost
    cost_ratio = annual_cost / max(abs(gross_return_annualized), 1e-6)

    return {
        "gross_return": round(gross_return_annualized, 4),
        "net_return": round(net_return, 4),
        "annual_cost": round(annual_cost, 4),
        "cost_ratio": round(cost_ratio, 4),
        "commission": commission,
        "slippage": slippage,
    }


# ── 3. 策略容量估算 ──────────────────────────────────────────────────────────


def estimate_capacity(
    capital: float,
    turnover_annualized: float,
    avg_daily_volume: float | None = None,
    max_participation_rate: float = 0.05,
) -> dict[str, Any]:
    """
    基于换手率和市场容量估算策略可管理资金规模。

    简化模型：
        capacity = base_capacity / max(turnover, 0.1)
        其中 base_capacity = capital × 10（经验系数）
        若有日成交量数据，额外用 max_participation_rate 做约束。

    Parameters
    ----------
    capital               : 当前资金规模
    turnover_annualized   : 年化换手率
    avg_daily_volume      : 标的日均成交量（人民币），None 时跳过成交量约束
    max_participation_rate: 最大参与率（默认 5%）

    Returns
    -------
    dict 包含：
        capacity_rmb          — 策略容量（人民币）
        capacity_limited_by   — 容量约束来源（turnover / volume）
        max_participation_rate— 最大参与率
    """
    base_capacity = capital * 10
    capacity_from_turnover = base_capacity / max(turnover_annualized, 0.1)

    # 若有日均成交量约束
    capacity_from_volume = float("inf")
    limited_by = "turnover"
    if avg_daily_volume is not None and avg_daily_volume > 0:
        # 年化可交易金额 = 日均量 × 参与率 × 250 天
        capacity_from_volume = avg_daily_volume * max_participation_rate * 250
        if capacity_from_volume < capacity_from_turnover:
            limited_by = "volume"

    capacity_rmb = min(capacity_from_turnover, capacity_from_volume)

    return {
        "capacity_rmb": round(capacity_rmb, 0),
        "capacity_limited_by": limited_by,
        "max_participation_rate": max_participation_rate,
    }


# ── 4. 调仓频率优化 ──────────────────────────────────────────────────────────


def optimize_rebalance_freq(
    gross_return_annualized: float,
    turnover_annualized: float,
    commission: float = 0.0003,
    slippage: float = 0.001,
    capital: float = 1000000.0,
) -> dict[str, Any]:
    """
    对比不同调仓频率（日/周/月/季）下的净收益，给出最优频率建议。

    假设：
        - 日度换手率 = turnover_annualized / 250
        - 周度换手率 ≈ 日度 × 5（累计）
        - 月度换手率 ≈ 日度 × 20
        - 季度换手率 ≈ 日度 × 60

        不同频率下的毛收益调整：
        - 日度：1.0x 基础
        - 周度：0.9x（信号衰减 10%）
        - 月度：0.7x
        - 季度：0.4x

    Parameters
    ----------
    gross_return_annualized : 年化毛收益（基于日度调仓）
    turnover_annualized     : 年化换手率
    commission             : 单边手续费
    slippage               : 单边滑点
    capital                : 资金规模

    Returns
    -------
    dict 包含：
        frequencies — [{freq, label, gross, cost, net, optimal}]
        optimal     — 最优频率
    """
    daily_turnover = turnover_annualized / 250

    freq_configs = [
        ("daily", "日度", 1.0, daily_turnover * 250),
        ("weekly", "周度", 0.90, daily_turnover * 5 * 52),
        ("monthly", "月度", 0.70, daily_turnover * 20 * 12),
        ("quarterly", "季度", 0.40, daily_turnover * 60 * 4),
    ]

    results = []
    best_net = -float("inf")
    best_freq = "monthly"

    for freq, label, return_factor, ann_turnover in freq_configs:
        adj_gross = gross_return_annualized * return_factor
        cost_per_turn = commission + slippage
        annual_cost = cost_per_turn * 2 * ann_turnover
        net = adj_gross - annual_cost

        results.append(
            {
                "freq": freq,
                "label": label,
                "gross": round(adj_gross, 4),
                "turnover": round(ann_turnover, 4),
                "cost": round(annual_cost, 4),
                "net": round(net, 4),
            }
        )

        if net > best_net:
            best_net = net
            best_freq = freq

    # 标记最优
    for r in results:
        r["optimal"] = r["freq"] == best_freq

    return {
        "frequencies": results,
        "optimal": best_freq,
    }


# ── 5. 成本敏感性矩阵 ──────────────────────────────────────────────────────


def calc_cost_sensitivity(
    gross_return_annualized: float,
    turnover_annualized: float,
    commission_range: list[float] | None = None,
    slippage_range: list[float] | None = None,
) -> dict[str, Any]:
    """
    计算手续费 × 滑点 → 净收益的敏感性矩阵（热力图数据）。

    Parameters
    ----------
    gross_return_annualized : 年化毛收益
    turnover_annualized     : 年化换手率
    commission_range       : 手续费列表
    slippage_range         : 滑点列表

    Returns
    -------
    dict 包含：
        commissions  — x 轴标签
        slippages    — y 轴标签
        net_returns  — 二维净收益矩阵
    """
    if commission_range is None:
        commission_range = [0.0001, 0.0003, 0.0005, 0.001, 0.002]
    if slippage_range is None:
        slippage_range = [0.0005, 0.001, 0.002, 0.005, 0.01]

    net_returns: list[list[float]] = []
    for slippage in slippage_range:
        row: list[float] = []
        for commission in commission_range:
            cost = (commission + slippage) * 2 * turnover_annualized
            net = gross_return_annualized - cost
            row.append(round(net, 4))
        net_returns.append(row)

    return {
        "commissions": [f"{c * 100:.2f}%" for c in commission_range],
        "slippages": [f"{s * 100:.2f}%" for s in slippage_range],
        "net_returns": net_returns,
    }


# ── 主入口：run_cost_analysis ─────────────────────────────────────────────────


def run_cost_analysis(
    turnover_series: list[float],
    gross_return_annualized: float,
    icir: float = 0.5,
    commission: float = 0.0003,
    slippage: float = 0.001,
    capital: float = 1000000.0,
    rebalance_freq: str = "monthly",
) -> dict[str, Any]:
    """
    聚合调用所有实盘评估方法，返回统一结构供 /cost-analysis 端点使用。

    Parameters
    ----------
    turnover_series         : 每期换手率序列
    gross_return_annualized : 年化毛收益（从 ICIR 估算或直接传入）
    icir                    : ICIR（用于毛收益估算的降级方案）
    commission              : 单边手续费
    slippage                : 单边滑点
    capital                 : 资金规模
    rebalance_freq          : 调仓频率

    Returns
    -------
    dict 包含所有分析结果
    """
    # 若无直接毛收益，用 ICIR 简化估算
    if gross_return_annualized == 0.0 and icir != 0.0:
        gross_return_annualized = min(abs(icir) * 0.08, 0.5)

    turnover_result = calc_turnover(turnover_series, rebalance_freq)
    annualized_turnover = turnover_result["annualized_turnover"]

    net_return_result = calc_net_returns(
        gross_return_annualized,
        annualized_turnover,
        commission,
        slippage,
    )

    capacity_result = estimate_capacity(capital, annualized_turnover)

    rebalance_result = optimize_rebalance_freq(
        gross_return_annualized,
        annualized_turnover,
        commission,
        slippage,
        capital,
    )

    sensitivity_result = calc_cost_sensitivity(
        gross_return_annualized,
        annualized_turnover,
    )

    return {
        **turnover_result,
        "gross_return_annualized": round(gross_return_annualized, 4),
        "net_return_annualized": net_return_result["net_return"],
        "capacity_rmb": capacity_result["capacity_rmb"],
        "cost_ratio": net_return_result["cost_ratio"],
        "commission": commission,
        "slippage": slippage,
        "capital": capital,
        "rebalance_optimization": rebalance_result,
        "cost_sensitivity": sensitivity_result,
    }
