"""
factor_engine/analysis/robustness.py
=====================================
因子稳定性分析模块

提供四种分析维度：
1. calc_rolling_ic      — 滚动窗口 IC/ICIR/胜率（6m / 1y / 2y）
2. calc_regime_split    — 市场环境分层（牛/熊/震荡）
3. calc_subgroup_ic     — 市值/行业分组 IC 对比
4. calc_parameter_sensitivity — 参数敏感性热力图（窗口 × 预测期）

所有函数均为纯计算逻辑，不依赖全局数据库；
调用方负责提供 factor_series / price_series 数组。
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

# ── 辅助函数 ──────────────────────────────────────────────────────────────────


def _ic(factor: np.ndarray, fwd_return: np.ndarray) -> float:
    """计算单期 Spearman IC，数据不足时返回 NaN。"""
    valid = np.isfinite(factor) & np.isfinite(fwd_return)
    if valid.sum() < 5:
        return float("nan")
    f = factor[valid]
    r = fwd_return[valid]
    # Spearman IC ≈ Pearson(rank(f), rank(r))
    rf = pd.Series(f).rank()
    rr = pd.Series(r).rank()
    return float(rf.corr(rr))


def _icir(ics: list[float]) -> float:
    valid = [x for x in ics if not math.isnan(x)]
    if len(valid) < 3:
        return float("nan")
    mean = sum(valid) / len(valid)
    std = (sum((x - mean) ** 2 for x in valid) / len(valid)) ** 0.5
    return mean / std if std > 0 else float("nan")


def _win_rate(ics: list[float]) -> float:
    valid = [x for x in ics if not math.isnan(x)]
    if not valid:
        return float("nan")
    return sum(1 for x in valid if x > 0) / len(valid)


# ── 1. 滚动窗口 IC ────────────────────────────────────────────────────────────


def calc_rolling_ic(
    factor_series: list[float],
    price_series: list[float],
    forward_days: int = 5,
) -> dict[str, Any]:
    """
    按不同滚动窗口（6m=120根K线 / 1y=250根 / 2y=500根）计算IC序列及汇总统计。

    Parameters
    ----------
    factor_series : 因子值序列（与 price_series 等长，按时间升序）
    price_series  : 收盘价序列
    forward_days  : 预测天数

    Returns
    -------
    dict 包含：
        ic_series   — 每根K线（步长=1）的 IC 值列表（用于前端折线图）
        windows     — {window_label: {ic_mean, icir, win_rate, n}}
    """
    n = len(factor_series)
    if n < forward_days + 10:
        return {"ic_series": [], "windows": {}}

    f = np.array(factor_series, dtype=float)
    p = np.array(price_series, dtype=float)

    # 计算单步前向收益
    fwd = np.full(n, float("nan"))
    for i in range(n - forward_days):
        if p[i] > 0:
            fwd[i] = (p[i + forward_days] - p[i]) / p[i]

    # 全序列逐点 IC（点对点，用于时序图）
    ic_series: list[float] = []
    window_size = min(20, n // 5)  # 短窗口用于时序图，保持平滑
    for i in range(n):
        start = max(0, i - window_size)
        ic_val = _ic(f[start : i + 1], fwd[start : i + 1])
        ic_series.append(ic_val if not math.isnan(ic_val) else None)  # type: ignore[arg-type]

    # 按固定窗口汇总
    window_map = {"6m": 120, "1y": 250, "2y": 500}
    windows: dict[str, dict[str, Any]] = {}
    for label, w in window_map.items():
        if n < w:
            continue
        segment_f = f[-w:]
        segment_fwd = fwd[-w:]
        ics = []
        step = max(1, w // 30)
        for i in range(0, len(segment_f) - forward_days, step):
            end = min(i + 20, len(segment_f))
            ic_val = _ic(segment_f[i:end], segment_fwd[i:end])
            if not math.isnan(ic_val):
                ics.append(ic_val)
        windows[label] = {
            "ic_mean": round(sum(ics) / len(ics), 4) if ics else None,
            "icir": round(_icir(ics), 4) if ics else None,
            "win_rate": round(_win_rate(ics), 4) if ics else None,
            "n": len(ics),
        }

    return {"ic_series": ic_series, "windows": windows}


# ── 2. 市场环境分层 ──────────────────────────────────────────────────────────


def calc_regime_split(
    factor_series: list[float],
    price_series: list[float],
    forward_days: int = 5,
    smooth_window: int = 20,
) -> dict[str, Any]:
    """
    按市场环境（牛/熊/震荡）分组计算 IC/ICIR/胜率。

    环境判断：以 smooth_window 天滚动均值与当前价格比较：
    - 牛市：价格 > 20日均线 × 1.02
    - 熊市：价格 < 20日均线 × 0.98
    - 震荡：介于两者之间

    Returns
    -------
    dict 包含 regimes: {bull/bear/sideways: {ic_mean, icir, win_rate, n}}
    """
    n = len(factor_series)
    if n < smooth_window + forward_days + 5:
        return {"regimes": {}}

    f = np.array(factor_series, dtype=float)
    p = np.array(price_series, dtype=float)

    fwd = np.full(n, float("nan"))
    for i in range(n - forward_days):
        if p[i] > 0:
            fwd[i] = (p[i + forward_days] - p[i]) / p[i]

    # 滚动均线
    ma = pd.Series(p).rolling(smooth_window, min_periods=1).mean().to_numpy()

    groups: dict[str, list[float]] = {"bull": [], "bear": [], "sideways": []}
    for i in range(smooth_window, n - forward_days):
        if not (np.isfinite(f[i]) and np.isfinite(fwd[i]) and ma[i] > 0):
            continue
        ratio = p[i] / ma[i]
        if ratio > 1.02:
            key = "bull"
        elif ratio < 0.98:
            key = "bear"
        else:
            key = "sideways"
        groups[key].append(_ic(f[max(0, i - 10) : i + 1], fwd[max(0, i - 10) : i + 1]))

    label_map = {"bull": "牛市", "bear": "熊市", "sideways": "震荡"}
    regimes: dict[str, dict[str, Any]] = {}
    for k, ics in groups.items():
        ics_clean = [x for x in ics if not math.isnan(x)]
        if not ics_clean:
            continue
        regimes[label_map[k]] = {
            "ic_mean": round(sum(ics_clean) / len(ics_clean), 4),
            "icir": round(_icir(ics_clean), 4),
            "win_rate": round(_win_rate(ics_clean), 4),
            "n": len(ics_clean),
        }

    return {"regimes": regimes}


# ── 3. 市值/行业分组 IC ──────────────────────────────────────────────────────


def calc_subgroup_ic(
    factor_series: list[float],
    price_series: list[float],
    forward_days: int = 5,
    n_groups: int = 3,
) -> dict[str, Any]:
    """
    将标的按因子均值水平分为 n_groups 组，分别计算 IC。
    （因为截面数据不足，此处用时序分位替代市值分组）

    Returns
    -------
    dict 包含 subgroups: [{label, ic_mean, icir, win_rate, n}]
    """
    n = len(factor_series)
    if n < forward_days + 30:
        return {"subgroups": []}

    f = np.array(factor_series, dtype=float)
    p = np.array(price_series, dtype=float)

    fwd = np.full(n, float("nan"))
    for i in range(n - forward_days):
        if p[i] > 0:
            fwd[i] = (p[i + forward_days] - p[i]) / p[i]

    # 按因子值分位划分组
    valid_mask = np.isfinite(f) & np.isfinite(fwd)
    f_valid = f[valid_mask]
    fwd_valid = fwd[valid_mask]
    if len(f_valid) < n_groups * 5:
        return {"subgroups": []}

    quantiles = np.quantile(f_valid, np.linspace(0, 1, n_groups + 1))
    labels = [f"Q{i + 1}（{'低' if i == 0 else '高' if i == n_groups - 1 else '中'}）" for i in range(n_groups)]

    subgroups = []
    for i in range(n_groups):
        lo, hi = quantiles[i], quantiles[i + 1]
        if i == n_groups - 1:
            mask = (f_valid >= lo) & (f_valid <= hi)
        else:
            mask = (f_valid >= lo) & (f_valid < hi)
        grp_f = f_valid[mask]
        grp_fwd = fwd_valid[mask]
        if len(grp_f) < 3:
            continue
        ics: list[float] = []
        step = max(1, len(grp_f) // 10)
        for j in range(0, len(grp_f) - 1, step):
            end = min(j + 5, len(grp_f))
            ic_val = _ic(grp_f[j:end], grp_fwd[j:end])
            if not math.isnan(ic_val):
                ics.append(ic_val)
        if not ics:
            continue
        subgroups.append(
            {
                "label": labels[i],
                "ic_mean": round(sum(ics) / len(ics), 4),
                "icir": round(_icir(ics), 4),
                "win_rate": round(_win_rate(ics), 4),
                "n": len(grp_f),
            }
        )

    return {"subgroups": subgroups}


# ── 4. 参数敏感性热力图 ──────────────────────────────────────────────────────


def calc_parameter_sensitivity(
    factor_series: list[float],
    price_series: list[float],
    windows: list[int] | None = None,
    forward_days_list: list[int] | None = None,
) -> dict[str, Any]:
    """
    在 windows × forward_days 的网格上计算 ICIR，输出热力图数据。

    Returns
    -------
    dict 包含：
        windows         — x 轴标签（滚动窗口）
        forward_days    — y 轴标签（预测天数）
        heatmap         — 二维 ICIR 矩阵（行=窗口, 列=预测天数）
    """
    if windows is None:
        windows = [20, 40, 60, 120, 250]
    if forward_days_list is None:
        forward_days_list = [1, 3, 5, 10, 20]

    n = len(factor_series)
    f = np.array(factor_series, dtype=float)
    p = np.array(price_series, dtype=float)

    heatmap: list[list[float | None]] = []

    for w in windows:
        row: list[float | None] = []
        for fd in forward_days_list:
            if n < w + fd + 5:
                row.append(None)
                continue
            fwd = np.full(n, float("nan"))
            for i in range(n - fd):
                if p[i] > 0:
                    fwd[i] = (p[i + fd] - p[i]) / p[i]
            seg_f = f[-w:]
            seg_fwd = fwd[-w:]
            ics: list[float] = []
            step = max(1, w // 20)
            for i in range(0, w - fd, step):
                end = min(i + 10, w)
                ic_val = _ic(seg_f[i:end], seg_fwd[i:end])
                if not math.isnan(ic_val):
                    ics.append(ic_val)
            icir_val = _icir(ics)
            row.append(round(icir_val, 3) if not math.isnan(icir_val) else None)
        heatmap.append(row)

    return {
        "windows": [str(w) for w in windows],
        "forward_days": [str(fd) for fd in forward_days_list],
        "heatmap": heatmap,
    }


# ── 主入口：run_robustness_analysis ──────────────────────────────────────────


def run_robustness_analysis(
    factor_series: list[float],
    price_series: list[float],
    forward_days: int = 5,
) -> dict[str, Any]:
    """
    聚合调用所有稳定性分析方法，返回统一结构供 /robustness 端点使用。

    Parameters
    ----------
    factor_series : 因子值序列
    price_series  : 收盘价序列
    forward_days  : 预测天数（默认 5）

    Returns
    -------
    {
      "rolling_ic": { ic_series, windows },
      "regime_split": { regimes },
      "subgroup_ic": { subgroups },
      "sensitivity": { windows, forward_days, heatmap }
    }
    """
    rolling = calc_rolling_ic(factor_series, price_series, forward_days)
    regime = calc_regime_split(factor_series, price_series, forward_days)
    subgroup = calc_subgroup_ic(factor_series, price_series, forward_days)
    sensitivity = calc_parameter_sensitivity(factor_series, price_series)

    return {
        "rolling_ic": rolling,
        "regime_split": regime,
        "subgroup_ic": subgroup,
        "sensitivity": sensitivity,
    }
