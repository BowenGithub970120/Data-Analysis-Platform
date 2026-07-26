"""
factor_engine/analysis/bootstrap.py
====================================
Bootstrap 检验模块

提供：
1. bootstrap_ic_test  — 重抽样 IC → 分布 → p-value
2. calc_ic_confidence   — IC 置信区间

调用方负责提供 ic_series 数组。
"""

from __future__ import annotations

import math
import random
from typing import Any

import numpy as np


def bootstrap_ic_test(
    ic_series: list[float],
    n_bootstrap: int = 1000,
    seed: int | None = None,
) -> dict[str, Any]:
    """
    对 IC 序列做 Bootstrap 重抽样检验。

    过程：
    1. 计算 IC 均值（observed）
    2. 对 IC 序列做 n_bootstrap 次有放回重抽样，每次计算均值
    3. 构建 Bootstrap 分布
    4. 计算 p-value = P(bootstrap_mean >= observed_mean)（双侧取 2*min）

    Parameters
    ----------
    ic_series   : IC 值序列（过滤后不含 NaN）
    n_bootstrap : 重抽样次数
    seed        : 随机种子

    Returns
    -------
    dict 包含：
        observed_mean     — 观测 IC 均值
        bootstrap_mean    — Bootstrap 分布均值
        bootstrap_std     — Bootstrap 分布标准差
        p_value           — 双侧 p-value
        ci_lower          — 95% 置信区间下界
        ci_upper          — 95% 置信区间上界
        significant       — 是否在 5% 水平显著
        distribution      — Bootstrap 均值分布（直方图数据，100 bins）
    """
    valid = [v for v in ic_series if v is not None and math.isfinite(v)]
    if len(valid) < 10:
        return {
            "observed_mean": None,
            "bootstrap_mean": None,
            "bootstrap_std": None,
            "p_value": None,
            "ci_lower": None,
            "ci_upper": None,
            "significant": False,
            "distribution": [],
        }

    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)

    observed = np.mean(valid)
    n = len(valid)
    arr = np.array(valid)

    # Bootstrap 重抽样
    bootstrap_means: list[float] = []
    for _ in range(n_bootstrap):
        sample = np.random.choice(arr, size=n, replace=True)
        bootstrap_means.append(float(np.mean(sample)))

    bs_array = np.array(bootstrap_means)
    bs_mean = float(np.mean(bs_array))
    bs_std = float(np.std(bs_array))

    # p-value（双侧）
    if bs_std > 0:
        # P(|bootstrap| >= |observed|)
        extreme_count = np.sum(np.abs(bs_array) >= np.abs(observed))
        p_value = float(extreme_count / n_bootstrap)
    else:
        p_value = 1.0

    # 95% 置信区间
    ci_lower = float(np.percentile(bs_array, 2.5))
    ci_upper = float(np.percentile(bs_array, 97.5))

    # 分布直方图（用于前端绘制）
    hist, bin_edges = np.histogram(bs_array, bins=50, density=True)
    bin_centers = ((bin_edges[:-1] + bin_edges[1:]) / 2).tolist()
    distribution = list(zip(bin_centers, hist.tolist(), strict=False))

    return {
        "observed_mean": round(observed, 4),
        "bootstrap_mean": round(bs_mean, 4),
        "bootstrap_std": round(bs_std, 4),
        "p_value": round(p_value, 4),
        "ci_lower": round(ci_lower, 4),
        "ci_upper": round(ci_upper, 4),
        "significant": p_value < 0.05,
        "distribution": distribution,
    }


# ── 辅助：IC 置信区间 ────────────────────────────────────────────────────────


def calc_ic_confidence(
    ic_series: list[float],
    confidence_level: float = 0.95,
) -> dict[str, Any]:
    """
    基于 IC 序列计算置信区间（非 Bootstrap，用 t 分布近似）。

    Parameters
    ----------
    ic_series         : IC 值序列
    confidence_level  : 置信水平

    Returns
    -------
    dict 包含：
        ic_mean  — IC 均值
        ic_std   — IC 标准差
        icir     — ICIR
        ci_lower — 置信区间下界
        ci_upper — 置信区间上界
        n        — 样本数
    """
    valid = [v for v in ic_series if v is not None and math.isfinite(v)]
    if len(valid) < 3:
        return {"ic_mean": None, "ic_std": None, "icir": None, "ci_lower": None, "ci_upper": None, "n": 0}

    n = len(valid)
    mean = sum(valid) / n
    std = (sum((v - mean) ** 2 for v in valid) / n) ** 0.5
    icir = mean / std if std > 0 else float("nan")

    # t 分布近似（大样本下 ≈ 正态）
    # 95% 对应 z ≈ 1.96
    z_map = {0.90: 1.645, 0.95: 1.96, 0.99: 2.576}
    z = z_map.get(confidence_level, 1.96)
    se = std / (n**0.5)

    return {
        "ic_mean": round(mean, 4),
        "ic_std": round(std, 4),
        "icir": round(icir, 4) if not math.isnan(icir) else None,
        "ci_lower": round(mean - z * se, 4),
        "ci_upper": round(mean + z * se, 4),
        "n": n,
    }


# ── 主入口：run_bootstrap_analysis ───────────────────────────────────────────


def run_bootstrap_analysis(
    ic_series: list[float],
    n_bootstrap: int = 1000,
) -> dict[str, Any]:
    """
    聚合调用 Bootstrap 分析方法，返回统一结构供 /bootstrap 端点使用。

    Parameters
    ----------
    ic_series   : IC 值序列
    n_bootstrap : 重抽样次数

    Returns
    -------
    dict 包含：
        bootstrap  — Bootstrap 检验结果
        confidence — IC 置信区间
    """
    bootstrap_result = bootstrap_ic_test(ic_series, n_bootstrap)
    confidence_result = calc_ic_confidence(ic_series)

    return {
        "bootstrap": bootstrap_result,
        "confidence": confidence_result,
    }
