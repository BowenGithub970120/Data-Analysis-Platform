"""
因子服务 — 工具函数
====================
从 factor_service.py 提取的纯工具函数和常量。
"""

from __future__ import annotations

import math
from typing import Any


def safe_float(val: Any, default: float | None = None) -> float | None:
    """安全转换为 float：NaN / Inf 返回 default（默认 None → JSON null）。"""
    try:
        f = float(val)
    except (ValueError, TypeError):
        return default
    if not math.isfinite(f):
        return default
    return f


def compute_quality_score(tear_sheet: dict[str, Any] | None) -> float | None:
    """
    计算因子质量评分（0-100，归一化公式）。
    公式：score = min(|ICIR|/2, 1)×40 + min(|IC|/0.1, 1)×30
                + max(winRate-0.5, 0)/0.5×20 + (1-min(turnover,1))×10
    """
    if not tear_sheet:
        return None
    ic_analysis = tear_sheet.get("ic_analysis", {}) or {}
    ic_summary = ic_analysis.get("ic_summary", {}) or {}
    if not ic_summary:
        return None
    first_key = next(iter(ic_summary), None)
    s = ic_summary.get(first_key, {}) if first_key else {}
    if not s:
        return None
    ic_mean = abs(float(s.get("mean", 0)))
    icir = abs(float(s.get("ir", 0)))
    ic_win_rate = float(s.get("positive_rate", 50)) / 100.0

    turnover_data = tear_sheet.get("turnover_analysis", {}) or {}
    turnover_mean = 0.5
    if isinstance(turnover_data, dict) and turnover_data.get("factor_autocorrelation"):
        fac_autocorr = turnover_data["factor_autocorrelation"]
        first_ac = next(iter(fac_autocorr.values()), None)
        if isinstance(first_ac, dict):
            turnover_mean = first_ac.get("mean", 0.5)

    score = (
        min(icir / 2.0, 1.0) * 40
        + min(ic_mean / 0.1, 1.0) * 30
        + max(ic_win_rate - 0.5, 0.0) / 0.5 * 20
        + max(1.0 - min(turnover_mean, 1.0), 0.0) * 10
    )
    return round(score, 1)


def score_to_grade(score: float | None) -> str:
    """评分 → 评级：A≥75, B≥55, C≥35, D<35"""
    if score is None:
        return "--"
    if score >= 75:
        return "A"
    if score >= 55:
        return "B"
    if score >= 35:
        return "C"
    return "D"


# ── 常量：备用股票列表 ──

FALLBACK_SZ = [
    "000001.SZ",
    "000002.SZ",
    "000063.SZ",
    "000100.SZ",
    "000166.SZ",
    "000333.SZ",
    "000338.SZ",
    "000425.SZ",
    "000538.SZ",
    "000568.SZ",
    "000625.SZ",
    "000651.SZ",
    "000725.SZ",
    "000768.SZ",
    "000776.SZ",
    "000858.SZ",
    "000876.SZ",
    "000895.SZ",
    "000938.SZ",
    "000963.SZ",
    "600000.SH",
    "600009.SH",
    "600016.SH",
    "600019.SH",
    "600028.SH",
    "600030.SH",
    "600036.SH",
    "600048.SH",
    "600050.SH",
    "600104.SH",
]

FALLBACK_SH = [
    "600000.SH",
    "600009.SH",
    "600016.SH",
    "600019.SH",
    "600028.SH",
    "600030.SH",
    "600036.SH",
    "600048.SH",
    "600050.SH",
    "600104.SH",
    "600276.SH",
    "600309.SH",
    "600406.SH",
    "600519.SH",
    "600570.SH",
    "600585.SH",
    "600588.SH",
    "600690.SH",
    "600745.SH",
    "600809.SH",
    "600887.SH",
    "600893.SH",
    "600900.SH",
    "600919.SH",
    "601006.SH",
]
