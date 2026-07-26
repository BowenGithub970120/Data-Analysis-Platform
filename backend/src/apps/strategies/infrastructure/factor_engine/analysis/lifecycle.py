"""
factor_engine/analysis/lifecycle.py
=====================================
因子生命周期分析模块

提供：
1. calc_rolling_ic_series — 滚动 IC 时序（步长=1，前端折线图）
2. detect_changepoints    — PELT 变点检测（因子结构变化）
3. calc_lifecycle_stats   — 生命周期统计摘要

调用方负责提供 factor_series / price_series 数组。
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd


def _spearman_ic(x: np.ndarray, y: np.ndarray) -> float:
    """快速 Spearman IC 计算。"""
    valid = np.isfinite(x) & np.isfinite(y)
    n = valid.sum()
    if n < 5:
        return float("nan")
    rx = pd.Series(x[valid]).rank().to_numpy()
    ry = pd.Series(y[valid]).rank().to_numpy()
    corr = np.corrcoef(rx, ry)[0, 1]
    return float(corr) if np.isfinite(corr) else float("nan")


# ── 1. 滚动 IC 时序 ──────────────────────────────────────────────────────────


def calc_rolling_ic_series(
    factor_series: list[float],
    price_series: list[float],
    forward_days: int = 5,
    window: int = 20,
) -> dict[str, Any]:
    """
    逐点计算滚动窗口 IC，返回 IC 时序。

    Parameters
    ----------
    factor_series : 因子值序列
    price_series  : 收盘价序列
    forward_days  : 前向收益天数
    window        : 滚动窗口大小

    Returns
    -------
    dict 包含：
        ic_series — IC 时序列表（index 为 K 线序号）
        window    — 使用的窗口大小
    """
    n = len(factor_series)
    if n < window + forward_days + 5:
        return {"ic_series": [], "window": window}

    f = np.array(factor_series, dtype=float)
    p = np.array(price_series, dtype=float)

    # 前向收益
    fwd = np.full(n, float("nan"))
    for i in range(n - forward_days):
        if p[i] > 0:
            fwd[i] = (p[i + forward_days] - p[i]) / p[i]

    ic_series: list[float | None] = []
    for i in range(n):
        start = max(0, i - window)
        if i - start < 5:
            ic_series.append(None)
            continue
        ic = _spearman_ic(f[start : i + 1], fwd[start : i + 1])
        ic_series.append(round(ic, 4) if not math.isnan(ic) else None)

    return {"ic_series": ic_series, "window": window}


# ── 2. PELT 变点检测 ────────────────────────────────────────────────────────


def detect_changepoints(
    ic_series: list[float | None],
    penalty: float = 10.0,
    min_segment: int = 20,
) -> dict[str, Any]:
    """
    基于 IC 序列的变点检测（简化 PELT 算法）。

    使用均值漂移模型：检测 IC 序列中均值发生显著变化的位置。
    由于 ruptures 库可能未安装，这里实现简化版本。

    Parameters
    ----------
    ic_series    : IC 时序（含 None）
    penalty      : 惩罚参数（越大变点越少）
    min_segment  : 最小段长度

    Returns
    -------
    dict 包含：
        changepoints — 变点位置列表（K线序号）
        segments     — 分段统计 [{start, end, ic_mean, icir, n}]
    """
    # 过滤有效值
    valid_data: list[tuple[int, float]] = []
    for i, v in enumerate(ic_series):
        if v is not None and math.isfinite(v):
            valid_data.append((i, v))

    if len(valid_data) < min_segment * 2:
        return {"changepoints": [], "segments": []}

    values = np.array([v for _, v in valid_data])
    indices = [i for i, _ in valid_data]
    n = len(values)

    # 简化 PELT：贪心搜索 IC 均值漂移最大的点
    changepoints: list[int] = []
    search_start = min_segment

    while search_start < n - min_segment:
        best_cost_reduction = 0.0
        best_cp = -1

        for cp in range(search_start, n - min_segment + 1):
            left_mean = np.mean(values[search_start - min_segment : cp])
            right_mean = np.mean(values[cp : cp + min_segment])
            cost_reduction = abs(right_mean - left_mean) * min_segment

            if cost_reduction > best_cost_reduction and cost_reduction > penalty * 0.01:
                best_cost_reduction = cost_reduction
                best_cp = cp

        if best_cp < 0:
            break

        changepoints.append(indices[best_cp])
        search_start = best_cp + min_segment

    # 生成分段统计
    boundaries = [0] + changepoints + [n]
    segments: list[dict[str, Any]] = []

    for i in range(len(boundaries) - 1):
        start = boundaries[i]
        end = boundaries[i + 1]
        seg_values = values[start:end]
        if len(seg_values) < 3:
            continue

        mean = float(np.mean(seg_values))
        std = float(np.std(seg_values))
        icir = mean / std if std > 0 else float("nan")

        segments.append(
            {
                "start": indices[start] if start < len(indices) else start,
                "end": indices[min(end - 1, len(indices) - 1)] if end <= len(indices) else end,
                "ic_mean": round(mean, 4),
                "icir": round(icir, 4) if not math.isnan(icir) else None,
                "n": len(seg_values),
            }
        )

    return {"changepoints": changepoints, "segments": segments}


# ── 3. 生命周期统计 ──────────────────────────────────────────────────────────


def calc_lifecycle_stats(
    ic_series: list[float | None],
    changepoints: list[int],
) -> dict[str, Any]:
    """
    基于变点检测结果计算生命周期统计。

    Parameters
    ----------
    ic_series    : IC 时序
    changepoints : 变点位置列表

    Returns
    -------
    dict 包含：
        total_periods   — 总分段数
        stable_periods  — IC 显著为正的段数
        declining       — IC 是否在衰退
        current_phase   — 当前阶段（stable / declining / recovering）
    """
    valid_ics = [v for v in ic_series if v is not None and math.isfinite(v)]
    if not valid_ics:
        return {
            "total_periods": 0,
            "stable_periods": 0,
            "declining": False,
            "current_phase": "unknown",
        }

    n = len(valid_ics)
    # 最近 1/3 vs 前 2/3 的 IC 均值对比
    recent = valid_ics[-max(1, n // 3) :]
    earlier = valid_ics[: max(1, 2 * n // 3)]

    recent_mean = sum(recent) / len(recent)
    earlier_mean = sum(earlier) / len(earlier)

    stable_periods = sum(1 for v in valid_ics if v > 0.03)
    declining = recent_mean < earlier_mean

    if recent_mean > 0.03:
        current_phase = "stable"
    elif declining:
        current_phase = "declining"
    else:
        current_phase = "recovering"

    return {
        "total_periods": len(changepoints) + 1,
        "stable_periods": stable_periods,
        "declining": declining,
        "current_phase": current_phase,
    }


# ── 主入口：run_lifecycle_analysis ────────────────────────────────────────────


def run_lifecycle_analysis(
    factor_series: list[float],
    price_series: list[float],
    forward_days: int = 5,
) -> dict[str, Any]:
    """
    聚合调用生命周期分析方法，返回统一结构供 /lifecycle 端点使用。

    Parameters
    ----------
    factor_series : 因子值序列
    price_series  : 收盘价序列
    forward_days  : 前向收益天数

    Returns
    -------
    dict 包含：
        rolling_ic   — {ic_series, window}
        changepoints — {changepoints, segments}
        lifecycle    — {total_periods, stable_periods, declining, current_phase}
    """
    rolling = calc_rolling_ic_series(factor_series, price_series, forward_days)
    changepoint_result = detect_changepoints(rolling["ic_series"])
    lifecycle = calc_lifecycle_stats(rolling["ic_series"], changepoint_result["changepoints"])

    return {
        "rolling_ic": rolling,
        "changepoints": changepoint_result,
        "lifecycle": lifecycle,
    }
