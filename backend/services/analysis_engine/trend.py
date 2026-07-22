"""
analysis_engine.trend — 时间序列趋势检测（纯函数）

两模块（Insight / Sktime）共用，不含业务逻辑和 IO。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import logging
logger = logging.getLogger(__name__)


def calc_linear_trend(series: pd.Series) -> tuple[float, float]:
    """
    计算时间序列的线性趋势（OLS）。

    Returns:
        (slope, trend_r2) — 斜率和决定系数 R²。
        如果样本量不足，返回 (nan, nan)。
    """
    s = series.dropna().astype(float)
    if len(s) < 2:
        return np.nan, np.nan
    x = np.arange(len(s), dtype=float)
    slope, intercept = np.polyfit(x, s.values, 1)
    fitted = slope * x + intercept
    ss_res = float(((s.values - fitted) ** 2).sum())
    ss_tot = float(((s.values - s.values.mean()) ** 2).sum())
    trend_r2 = float(1 - ss_res / ss_tot) if ss_tot != 0 else 0.0
    return float(slope), trend_r2


def calc_autocorrelation(series: pd.Series, lag: int = 1) -> float:
    """计算指定 lag 的自相关系数，样本不足时返回 nan。"""
    s = series.dropna().astype(float)
    if len(s) <= lag + 1:
        return np.nan
    val = s.autocorr(lag=lag)
    return float(val) if not (isinstance(val, float) and np.isnan(val)) else np.nan


def is_approx_stationary(
    series: pd.Series,
    level_autocorr_threshold: float = 0.85,
    diff_autocorr_threshold: float = 0.5,
    trend_r2_threshold: float = 0.65,
    min_diff_len: int = 12,
) -> bool:
    """
    近似平稳性判断（不依赖 ADF，用自相关+趋势 R² 快速判断）。

    策略：
    - level 自相关 < 0.85（无强持续性）
    - 一阶差分自相关 < 0.5（差分后无强持续性）
    - 趋势 R² < 0.65（无强线性趋势）
    """
    s = series.dropna().astype(float)
    diff = s.diff().dropna()
    if len(diff) < min_diff_len:
        return False

    level_ac = calc_autocorrelation(s, lag=1)
    diff_ac = calc_autocorrelation(diff, lag=1)
    _, trend_r2 = calc_linear_trend(s)

    return bool(
        (not np.isnan(level_ac) and abs(level_ac) < level_autocorr_threshold)
        and (not np.isnan(diff_ac) and abs(diff_ac) < diff_autocorr_threshold)
        and (not np.isnan(trend_r2) and trend_r2 < trend_r2_threshold)
    )


# ── ACF / PACF 多阶计算 ─────────────────────────────────────────────────────


def calc_acf(series: pd.Series, nlags: int = 20) -> list[float]:
    """
    计算时间序列的自相关函数（ACF），返回 nlags 个值。

    使用 statsmodels.tsa.stattools.acf，样本不足时返回空列表。
    nlags 自动截断为 min(nlags, len(series) // 2 - 1)。
    """
    s = series.dropna().astype(float)
    effective_nlags = min(nlags, max(1, len(s) // 2 - 1))
    if len(s) < 4 or effective_nlags < 1:
        return []
    try:
        from statsmodels.tsa.stattools import acf as _acf

        values = _acf(s, nlags=effective_nlags, fft=False)
        # _acf returns values for lags 0..nlags; drop lag-0
        return [float(v) for v in values[1:]]
    except Exception as e:# 回退：pandas 逐 lag 计算
        logger.exception("Unexpected error in trend")

        result: list[float] = []
        for lag in range(1, effective_nlags + 1):
            if len(s) <= lag + 1:
                break
            val = s.autocorr(lag=lag)
            result.append(float(val) if not (isinstance(val, float) and np.isnan(val)) else np.nan)
        return result


def calc_pacf(series: pd.Series, nlags: int = 20) -> list[float]:
    """
    计算时间序列的偏自相关函数（PACF），返回 nlags 个值。

    使用 statsmodels.tsa.stattools.pacf，样本不足时返回空列表。
    nlags 自动截断为 min(nlags, len(series) // 2 - 1)。
    """
    s = series.dropna().astype(float)
    effective_nlags = min(nlags, max(1, len(s) // 2 - 1))
    if len(s) < 4 or effective_nlags < 1:
        return []
    try:
        from statsmodels.tsa.stattools import pacf as _pacf

        values = _pacf(s, nlags=effective_nlags, method="yw")
        return [float(v) for v in values[1:]]
    except Exception as e:# 回退：返回 NaN 占位
        logger.exception("Unexpected error in trend")

        return [np.nan] * effective_nlags


def calc_acf_pacf(
    series: pd.Series,
    nlags: int = 20,
) -> tuple[list[int], list[float], list[int], list[float]]:
    """
    计算时间序列的 ACF 和 PACF。

    Returns:
        (acf_lags, acf_values, pacf_lags, pacf_values)
        每个列表长度 = min(nlags, len(series) // 2 - 1)
    """
    s = series.dropna().astype(float)
    effective_nlags = min(nlags, max(1, len(s) // 2 - 1))
    if len(s) < 4 or effective_nlags < 1:
        return [], [], [], []

    acf_vals = calc_acf(s, nlags=effective_nlags)
    pacf_vals = calc_pacf(s, nlags=effective_nlags)
    lags = list(range(1, len(acf_vals) + 1))

    return lags, acf_vals, list(range(1, len(pacf_vals) + 1)), pacf_vals
