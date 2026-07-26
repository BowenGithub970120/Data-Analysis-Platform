"""
market_sktime/diagnostics.py - 诊断与分解服务
===========================================
提供残差诊断、季节分解等功能。
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd
from statsmodels.tsa.stattools import acf, pacf

from backend.src.apps.market_data.infrastructure.market_sktime.utils import SktimeUtilsService

logger = logging.getLogger(__name__)


class SktimeDiagnosticsService:
    """诊断与分解服务"""

    def __init__(self, utils_service: SktimeUtilsService) -> None:
        self._utils = utils_service

    def build_diagnostics_summary(
        self,
        train_result: dict[str, Any],
        timestamps: list[str],
        values: list[float],
    ) -> dict[str, Any]:
        """构建诊断摘要"""
        series = pd.Series([float(value) for value in values], index=pd.to_datetime(timestamps))
        fitted_points = train_result.get("fitted_points") or []
        fitted_map = {
            pd.Timestamp(str(item["timestamp"])): float(item["value"])
            for item in fitted_points
            if item.get("value") is not None
        }
        fitted_series = pd.Series(
            [fitted_map.get(index, float("nan")) for index in series.index], index=series.index, dtype=float
        )
        residuals = (series - fitted_series).dropna()

        if residuals.empty:
            return {
                "residual_sample_size": 0,
                "status": "insufficient",
                "summary": "样本不足，暂无法生成残差诊断。",
                "warnings": ["残差样本为空，建议先检查拟合值输出。"],
                "residual_points": [],
                "acf": [],
                "pacf": [],
                "residual_histogram": [],
                "residual_bands": None,
                "distribution": None,
            }

        residual_std = float(residuals.std(ddof=0)) if len(residuals) > 1 else 0.0
        residual_mean = float(residuals.mean())
        abs_mean = abs(float(series.mean())) if len(series) else 0.0
        mean_ratio = abs(residual_mean) / abs_mean if abs_mean else 0.0
        max_lag = max(1, min(6, len(residuals) - 1))
        acf_values = acf(residuals, nlags=max_lag, fft=False) if len(residuals) > 2 else [1.0]
        pacf_values = pacf(residuals, nlags=max_lag) if len(residuals) > 3 else [1.0]
        acf_points = [{"lag": lag, "value": float(value)} for lag, value in enumerate(acf_values[1:], start=1)]
        pacf_points = [{"lag": lag, "value": float(value)} for lag, value in enumerate(pacf_values[1:], start=1)]
        has_autocorr = any(abs(item["value"]) >= 0.35 for item in acf_points)

        warnings: list[str] = []
        if mean_ratio >= 0.05:
            warnings.append("残差均值偏离 0 较明显，模型可能存在系统性高估或低估。")
        if has_autocorr:
            warnings.append("残差仍存在明显自相关，建议补充季节项或外生变量。")
        if residual_std and abs_mean and residual_std / abs_mean > 0.18:
            warnings.append("残差波动偏大，预测区间应保守解释。")

        distribution = {
            "mean": residual_mean,
            "std": residual_std,
            "min": float(residuals.min()),
            "max": float(residuals.max()),
            "q10": float(residuals.quantile(0.1)),
            "median": float(residuals.quantile(0.5)),
            "q90": float(residuals.quantile(0.9)),
        }
        residual_bands = {
            "upper_1sigma": residual_mean + residual_std,
            "lower_1sigma": residual_mean - residual_std,
            "upper_2sigma": residual_mean + residual_std * 2,
            "lower_2sigma": residual_mean - residual_std * 2,
        }
        hist_counts, hist_edges = np.histogram(
            residuals.to_numpy(dtype=float), bins=min(8, max(4, len(residuals) // 3))
        )
        residual_histogram = [
            {
                "label": f"{hist_edges[index]:.2f} ~ {hist_edges[index + 1]:.2f}",
                "count": int(hist_counts[index]),
            }
            for index in range(len(hist_counts))
        ]
        return {
            "residual_sample_size": int(residuals.shape[0]),
            "status": "warning" if warnings else "healthy",
            "summary": "残差存在进一步优化空间。" if warnings else "残差表现平稳，可继续作为当前主模型参考。",
            "warnings": warnings,
            "residual_mean": residual_mean,
            "residual_std": residual_std,
            "residual_points": [
                {"timestamp": index.strftime("%Y-%m-%d"), "value": float(value)} for index, value in residuals.items()
            ],
            "acf": acf_points,
            "pacf": pacf_points,
            "residual_histogram": residual_histogram,
            "residual_bands": residual_bands,
            "distribution": distribution,
        }

    def build_seasonal_decomposition_summary(
        self,
        timestamps: list[str],
        values: list[float],
        frequency: str,
    ) -> dict[str, Any]:
        """构建季节分解摘要 — 委托到共享分析引擎。"""
        from backend.src.apps.market_insight.infrastructure.analysis_engine.seasonal import decompose_series

        freq = str(frequency or "M").upper()
        series = pd.Series([float(v) for v in values], index=pd.to_datetime(timestamps))
        result = decompose_series(
            series=series,
            model="auto",
            frequency=freq,
            date_format="%Y-%m-%d",
        )
        return result.to_sktime_format()
