"""
统计诊断工具（Insight 层）

纯函数实现已迁移到 analysis_engine/，本文件保持向后兼容导出。
SeriesDiagnostics 的计算逻辑使用共享层的 trend/diagnostics 模块。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from backend.src.apps.market_insight.infrastructure.analysis_engine.diagnostics import (
    ljung_box_test,
    regression_diagnostics,
)

# 从共享层重新导出（消除重复实现）
from backend.src.apps.market_insight.infrastructure.analysis_engine.metrics import (
    calc_mae,
    calc_mape,
    calc_mbe,
    calc_peak_deviation,
    calc_rmse,
)
from backend.src.apps.market_insight.infrastructure.analysis_engine.trend import (
    calc_autocorrelation,
    calc_linear_trend,
    is_approx_stationary,
)

from .constants import SeriesDiagnostics

__all__ = [
    "calc_mape",
    "calc_mae",
    "calc_rmse",
    "calc_mbe",
    "calc_peak_deviation",
    "calc_series_diagnostics",
    "ljung_box_test",
    "regression_diagnostics",
]


def calc_series_diagnostics(series: pd.Series, name: str) -> SeriesDiagnostics:
    """计算序列诊断指标，返回 SeriesDiagnostics dataclass。"""
    s = series.dropna().astype(float)
    if s.empty:
        return SeriesDiagnostics(name, 0, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, False)

    mean_v = float(s.mean())
    std_v = float(s.std(ddof=0)) if len(s) > 1 else 0.0
    cv = float(std_v / mean_v) if mean_v != 0 else np.nan
    yoy = s.pct_change(12).replace([np.inf, -np.inf], np.nan).dropna()
    yoy_vol = float(yoy.std(ddof=0)) if len(yoy) > 1 else np.nan

    level_autocorr = calc_autocorrelation(s, lag=1)
    diff = s.diff().dropna()
    diff_autocorr = calc_autocorrelation(diff, lag=1)
    slope, trend_r2 = calc_linear_trend(s)

    approx_stationary = is_approx_stationary(s)

    return SeriesDiagnostics(
        name,
        int(len(s)),
        mean_v,
        std_v,
        cv,
        yoy_vol,
        level_autocorr,
        diff_autocorr,
        slope if not np.isnan(slope) else np.nan,
        trend_r2,
        approx_stationary,
    )
