"""
季节分解引擎 — 统一 Insight 和 Sktime 的季节分解实现

优先使用 statsmodels 的 seasonal_decompose（标准实现），
失败时 fallback 到手动 rolling mean + 分组方法（Insight 旧逻辑）。

两种调用方式：
1. Insight 风格：返回 {trend, seasonal, residual} 各含 {date, value} 列表
2. Sktime 风格：返回含 detected/model/period/points/seasonal_profile 的摘要
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class SeasonalDecompositionResult:
    """季节分解统一结果。"""

    detected: bool
    model: str  # "additive" | "multiplicative"
    period: int
    timestamps: list[str]  # 统一为 "YYYY-MM" 或 "YYYY-MM-DD"
    observed: list[float | None]
    trend: list[float | None]
    seasonal: list[float | None]
    residual: list[float | None]
    seasonal_profile: list[dict[str, Any]]  # 各季节桶的统计

    def to_insight_format(self) -> dict[str, list[dict[str, Any]]]:
        """转换为 Insight 前端期望的 {trend, seasonal, residual} 格式。"""
        result: dict[str, list[dict[str, Any]]] = {"trend": [], "seasonal": [], "residual": []}
        for i, ts in enumerate(self.timestamps):
            result["trend"].append({"date": ts, "value": self.trend[i]})
            result["seasonal"].append({"date": ts, "value": self.seasonal[i]})
            result["residual"].append({"date": ts, "value": self.residual[i]})
        return result

    def to_sktime_format(self) -> dict[str, Any]:
        """转换为 Sktime 前端期望的摘要格式。"""
        points = []
        for i, ts in enumerate(self.timestamps):
            points.append(
                {
                    "timestamp": ts,
                    "observed": self.observed[i],
                    "trend": self.trend[i],
                    "seasonal": self.seasonal[i],
                    "residual": self.residual[i],
                }
            )
        summary = (
            f"已基于 {self.period} 周期生成季节分解，可查看趋势、季节项与残差。"
            if self.detected
            else "样本长度不足，暂不生成季节分解图。"
        )
        return {
            "detected": self.detected,
            "model": self.model,
            "period": self.period,
            "summary": summary,
            "points": points,
            "seasonal_profile": self.seasonal_profile,
        }


def decompose_series(
    series: pd.Series,
    period: int | None = None,
    model: str = "auto",
    frequency: str = "M",
    date_format: str = "%Y-%m",
) -> SeasonalDecompositionResult:
    """统一的季节分解入口。

    Args:
        series: 带 DatetimeIndex 的时序数据
        period: 季节周期（None 则按 frequency 自动推断）
        model: "additive" | "multiplicative" | "auto"（自动选择）
        frequency: "M" | "Q" | "D"
        date_format: 日期标签格式

    Returns:
        SeasonalDecompositionResult 统一结果
    """
    s = series.dropna().astype(float)
    # 去重 index：monthly_df.set_index("date") 可能产生重复日期
    # → decompose 结果出现重复 date → 前端 Map 去重后值被 null 覆盖
    s = s[~s.index.duplicated(keep="last")]
    if s.empty:
        return _empty_result(period or 0, model)

    # 若 index 不是 DatetimeIndex，尝试将其转换
    if not isinstance(s.index, pd.DatetimeIndex):
        try:
            s.index = pd.to_datetime(s.index)
        except Exception as _exc:
            # 原始 index 无法解析为日期（如纯整数行号），生成等步长 DatetimeIndex
            logger.exception("Suppressed error in seasonal")
            freq_map = {"M": "MS", "Q": "QS", "D": "D"}
            freq_str = freq_map.get(str(frequency or "M").upper()[0], "MS")
            s.index = pd.date_range(start="2000-01-01", periods=len(s), freq=freq_str)

    # 自动推断周期
    if period is None or period <= 0:
        freq = str(frequency or "M").upper()
        period = 12 if freq.startswith("M") else 4 if freq.startswith("Q") else 7 if freq.startswith("D") else 0

    if period <= 1 or len(s) < period * 2:
        return _empty_result(period, model)

    # 自动选择模型类型
    if model == "auto":
        model = "multiplicative" if (s > 0).all() else "additive"

    # 优先用 statsmodels
    result = _decompose_statsmodels(s, period, model, date_format)
    if result is not None:
        return result

    # Fallback: 手动分解（Insight 旧逻辑）
    return _decompose_manual(s, period, model, date_format)


def _decompose_statsmodels(
    s: pd.Series,
    period: int,
    model: str,
    date_format: str,
) -> SeasonalDecompositionResult | None:
    """用 statsmodels.tsa.seasonal.seasonal_decompose 做标准分解。"""
    try:
        from statsmodels.tsa.seasonal import seasonal_decompose

        decomposition = seasonal_decompose(s, model=model, period=period, extrapolate_trend="freq")
    except Exception as _exc:
        logger.debug("statsmodels seasonal_decompose failed, falling back to manual", exc_info=True)
        return None

    if len(s.index) > 0 and hasattr(s.index[0], "strftime"):
        timestamps = [d.strftime(date_format) for d in s.index]
    else:
        logger.debug(
            "seasonal_decompose: Series index is not DatetimeIndex (type=%s). "
            "Passing date-indexed series is recommended for correct date labels.",
            type(s.index).__name__,
        )
        timestamps = [str(i) for i in range(len(s.index))]
    observed = [_safe_float(decomposition.observed.get(d)) for d in s.index]
    trend = [_safe_float(decomposition.trend.get(d)) for d in s.index]
    seasonal = [_safe_float(decomposition.seasonal.get(d)) for d in s.index]
    residual = [_safe_float(decomposition.resid.get(d)) for d in s.index]

    seasonal_profile = _build_seasonal_profile(s, decomposition.seasonal, date_format)
    return SeasonalDecompositionResult(
        detected=True,
        model=model,
        period=period,
        timestamps=timestamps,
        observed=observed,
        trend=trend,
        seasonal=seasonal,
        residual=residual,
        seasonal_profile=seasonal_profile,
    )


def _decompose_manual(
    s: pd.Series,
    period: int,
    model: str,
    date_format: str,
) -> SeasonalDecompositionResult:
    """手动经典分解（rolling mean + 季节分组）。"""
    dates = s.index
    values = s.reset_index(drop=True)

    trend = values.rolling(window=period, center=True, min_periods=1).mean()

    if model == "multiplicative":
        safe_trend = trend.replace(0, np.nan)
        detrended = values / safe_trend
        seasonality_template = (
            detrended.groupby(np.arange(len(detrended)) % period).mean().replace([np.inf, -np.inf], np.nan).fillna(1.0)
        )
        seasonal = pd.Series([seasonality_template[i % period] for i in range(len(values))])
        residual = values / (safe_trend * seasonal.replace(0, np.nan))
    else:
        detrended = values - trend
        seasonality_template = detrended.groupby(np.arange(len(detrended)) % period).mean()
        seasonal = pd.Series([seasonality_template[i % period] for i in range(len(values))])
        residual = values - trend - seasonal

    timestamps = [d.strftime(date_format) if hasattr(d, "strftime") else str(d) for d in dates]
    if len(dates) > 0 and not hasattr(dates[0], "strftime"):
        logger.debug(
            "seasonal_decompose (manual): Series index is not DatetimeIndex (type=%s). "
            "Passing date-indexed series is recommended for correct date labels.",
            type(dates).__name__,
        )
    observed = [float(v) for v in values]
    trend_list = [float(v) if not pd.isna(v) else None for v in trend]
    seasonal_list = [float(v) if not pd.isna(v) else None for v in seasonal]
    residual_list = [float(v) if not pd.isna(v) else None for v in residual]

    return SeasonalDecompositionResult(
        detected=True,
        model=model,
        period=period,
        timestamps=timestamps,
        observed=observed,
        trend=trend_list,
        seasonal=seasonal_list,
        residual=residual_list,
        seasonal_profile=[],  # 手动方式暂不生成季节剖面
    )


def _build_seasonal_profile(
    series: pd.Series,
    seasonal_component: pd.Series,
    date_format: str,
) -> list[dict[str, Any]]:
    """构建各季节桶的统计摘要。"""
    freq = getattr(series.index, "freqstr", "") or "M"
    freq = str(freq).upper()
    timestamps = series.index.tolist()
    # 确保时间戳为 datetime 类型（不支持整数索引的场景）
    if timestamps and not hasattr(timestamps[0], "strftime"):
        # 整数索引 → 无法构建季节配置，返回空
        return []
    seasonal_frame = pd.DataFrame({"timestamp": timestamps, "seasonal": seasonal_component.values})
    if freq.startswith("M") or "M" in freq:
        seasonal_frame["bucket"] = seasonal_frame["timestamp"].dt.month.map(lambda m: f"{m:02d}月")
    elif freq.startswith("Q"):
        seasonal_frame["bucket"] = seasonal_frame["timestamp"].dt.quarter.map(lambda q: f"Q{q}")
    else:
        seasonal_frame["bucket"] = seasonal_frame["timestamp"].dt.dayofweek.map(
            lambda d: ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][d]
        )
    return [
        {
            "bucket": str(bucket),
            "mean": float(group["seasonal"].mean()),
            "min": float(group["seasonal"].min()),
            "max": float(group["seasonal"].max()),
        }
        for bucket, group in seasonal_frame.groupby("bucket", sort=False)
    ]


def _empty_result(period: int, model: str) -> SeasonalDecompositionResult:
    return SeasonalDecompositionResult(
        detected=False,
        model=model if model != "auto" else "additive",
        period=period,
        timestamps=[],
        observed=[],
        trend=[],
        seasonal=[],
        residual=[],
        seasonal_profile=[],
    )


def _safe_float(value: Any) -> float | None:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
