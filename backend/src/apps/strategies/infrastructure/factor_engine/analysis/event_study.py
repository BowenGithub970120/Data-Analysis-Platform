"""
factor_engine/analysis/event_study.py
======================================
事件驱动分析模块

提供：
1. calc_event_impact   — 因子事件冲击分析（因子极端值对应的前后收益）
2. calc_event_curve     — 事件窗口收益曲线（T-N → T → T+N）

调用方负责提供 factor_series / price_series 数组。
"""

from __future__ import annotations

from typing import Any

import numpy as np


def calc_event_impact(
    factor_series: list[float],
    price_series: list[float],
    n_std: float = 2.0,
    forward_days: int = 10,
    backward_days: int = 5,
) -> dict[str, Any]:
    """
    识别因子极端值事件（因子值 > n_std 或 < -n_std），
    统计事件前后收益表现。

    Parameters
    ----------
    factor_series : 因子值序列（已标准化）
    price_series  : 收盘价序列
    n_std         : 极端值阈值（标准差倍数）
    forward_days  : 事件后观察天数
    backward_days : 事件前回溯天数

    Returns
    -------
    dict 包含：
        n_events        — 事件总数
        positive_events — 正向事件数（因子极端正）
        negative_events — 负向事件数（因子极端负）
        avg_fwd_return  — 平均事件后收益
        avg_bwd_return  — 平均事件前收益
        events          — 事件列表 [{index, factor_value, fwd_return, bwd_return, direction}]
    """
    n = len(factor_series)
    if n < forward_days + backward_days + 5:
        return {
            "n_events": 0,
            "positive_events": 0,
            "negative_events": 0,
            "avg_fwd_return": None,
            "avg_bwd_return": None,
            "events": [],
        }

    f = np.array(factor_series, dtype=float)
    p = np.array(price_series, dtype=float)

    # 计算因子均值和标准差
    f_mean = np.nanmean(f)
    f_std = np.nanstd(f)
    if f_std == 0 or not np.isfinite(f_std):
        return {
            "n_events": 0,
            "positive_events": 0,
            "negative_events": 0,
            "avg_fwd_return": None,
            "avg_bwd_return": None,
            "events": [],
        }

    threshold = n_std * f_std
    events: list[dict[str, Any]] = []

    for i in range(backward_days, n - forward_days):
        if not np.isfinite(f[i]):
            continue

        # 检查是否极端值
        if f[i] > f_mean + threshold:
            direction = "positive"
        elif f[i] < f_mean - threshold:
            direction = "negative"
        else:
            continue

        # 事件前收益
        bwd_return = None
        if p[i - backward_days] > 0:
            bwd_return = (p[i] - p[i - backward_days]) / p[i - backward_days]

        # 事件后收益
        fwd_return = None
        if p[i] > 0 and i + forward_days < n:
            fwd_return = (p[i + forward_days] - p[i]) / p[i]

        events.append(
            {
                "index": i,
                "factor_value": round(float(f[i]), 4),
                "fwd_return": round(fwd_return, 4) if fwd_return is not None else None,
                "bwd_return": round(bwd_return, 4) if bwd_return is not None else None,
                "direction": direction,
            }
        )

    # 统计
    n_events = len(events)
    positive_events = sum(1 for e in events if e["direction"] == "positive")
    negative_events = sum(1 for e in events if e["direction"] == "negative")

    fwd_returns = [e["fwd_return"] for e in events if e["fwd_return"] is not None]
    bwd_returns = [e["bwd_return"] for e in events if e["bwd_return"] is not None]

    avg_fwd = round(sum(fwd_returns) / len(fwd_returns), 4) if fwd_returns else None
    avg_bwd = round(sum(bwd_returns) / len(bwd_returns), 4) if bwd_returns else None

    return {
        "n_events": n_events,
        "positive_events": positive_events,
        "negative_events": negative_events,
        "avg_fwd_return": avg_fwd,
        "avg_bwd_return": avg_bwd,
        "events": events[:50],  # 最多返回 50 个事件
    }


# ── 2. 事件窗口收益曲线 ──────────────────────────────────────────────────────


def calc_event_curve(
    factor_series: list[float],
    price_series: list[float],
    n_std: float = 2.0,
    window_before: int = 10,
    window_after: int = 20,
) -> dict[str, Any]:
    """
    计算事件窗口内的平均收益曲线（T-N → T → T+N）。

    Parameters
    ----------
    factor_series  : 因子值序列
    price_series   : 收盘价序列
    n_std          : 极端值阈值
    window_before  : 事件前观察天数
    window_after   : 事件后观察天数

    Returns
    -------
    dict 包含：
        dates     — 相对日期标签（T-10, T-9, ..., T, T+1, ..., T+20）
        positive  — 正向事件平均收益曲线
        negative  — 负向事件平均收益曲线
        all       — 全部事件平均收益曲线
    """
    n = len(factor_series)
    total_window = window_before + window_after + 1

    if n < total_window + 5:
        return {"dates": [], "positive": [], "negative": [], "all": []}

    f = np.array(factor_series, dtype=float)
    p = np.array(price_series, dtype=float)

    f_mean = np.nanmean(f)
    f_std = np.nanstd(f)
    if f_std == 0 or not np.isfinite(f_std):
        return {"dates": [], "positive": [], "negative": [], "all": []}

    threshold = n_std * f_std

    # 收集各事件的收益曲线
    positive_curves: list[list[float]] = []
    negative_curves: list[list[float]] = []

    for i in range(window_before, n - window_after):
        if not np.isfinite(f[i]) or not np.isfinite(p[i]):
            continue

        direction = None
        if f[i] > f_mean + threshold:
            direction = "positive"
        elif f[i] < f_mean - threshold:
            direction = "negative"
        else:
            continue

        # 计算事件窗口内每日相对收益
        curve: list[float] = []
        for j in range(i - window_before, i + window_after + 1):
            if j < 0 or j >= n or p[i] == 0:
                curve.append(float("nan"))
            else:
                curve.append((p[j] - p[i]) / p[i])

        if direction == "positive":
            positive_curves.append(curve)
        else:
            negative_curves.append(curve)

    # 计算平均曲线
    def _avg_curve(curves: list[list[float]]) -> list[float | None]:
        if not curves:
            return []
        arr = np.array(curves)
        means = np.nanmean(arr, axis=0)
        return [round(float(v), 4) if np.isfinite(v) else None for v in means]

    # 日期标签
    dates = [f"T{d:+d}" if d != 0 else "T" for d in range(-window_before, window_after + 1)]

    positive_avg = _avg_curve(positive_curves)
    negative_avg = _avg_curve(negative_curves)

    # 全部事件平均
    all_curves = positive_curves + negative_curves
    all_avg = _avg_curve(all_curves)

    return {
        "dates": dates,
        "positive": positive_avg,
        "negative": negative_avg,
        "all": all_avg,
    }


# ── 主入口：run_event_study ──────────────────────────────────────────────────


def run_event_study(
    factor_series: list[float],
    price_series: list[float],
    n_std: float = 2.0,
    forward_days: int = 10,
) -> dict[str, Any]:
    """
    聚合调用事件分析方法，返回统一结构供 /event-study 端点使用。

    Parameters
    ----------
    factor_series : 因子值序列
    price_series  : 收盘价序列
    n_std         : 极端值阈值
    forward_days  : 事件后观察天数

    Returns
    -------
    dict 包含：
        impact — 事件冲击统计
        curve  — 事件窗口收益曲线
    """
    impact = calc_event_impact(factor_series, price_series, n_std, forward_days)
    curve = calc_event_curve(factor_series, price_series, n_std)

    return {
        "impact": impact,
        "curve": curve,
    }
