"""
Batch 7: 残差修正改进 — 连续 N 期同方向检测 + 指数平滑

纯函数模块，不含业务逻辑和 IO。
被 residual_corrected.py 的 backtest() 调用，增强残差修正能力。
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def detect_bias_streak(
    residual_series: pd.Series,
    min_streak: int = 3,
) -> dict[str, object]:
    """检测残差序列中连续同方向偏差。

    Args:
        residual_series: 残差序列（actual - predicted）
        min_streak: 触发修正的最小连续期数

    Returns:
        {
            "has_streak": bool,
            "streak_length": int,
            "streak_direction": "positive" | "negative" | None,
            "streak_residuals": list[float],
            "last_residual": float,
        }
    """
    residuals = residual_series.dropna().values
    n = len(residuals)
    if n < min_streak:
        return {
            "has_streak": False,
            "streak_length": 0,
            "streak_direction": None,
            "streak_residuals": [],
            "last_residual": float(residuals[-1]) if n > 0 else 0.0,
        }

    # 从末尾向前扫描，找最长连续同方向
    last_sign = 1 if residuals[-1] > 0 else (-1 if residuals[-1] < 0 else 0)
    if last_sign == 0:
        return {
            "has_streak": False,
            "streak_length": 0,
            "streak_direction": None,
            "streak_residuals": [],
            "last_residual": float(residuals[-1]),
        }

    streak_len = 1
    for i in range(n - 2, -1, -1):
        current_sign = 1 if residuals[i] > 0 else (-1 if residuals[i] < 0 else 0)
        if current_sign == last_sign:
            streak_len += 1
        else:
            break

    has_streak = streak_len >= min_streak
    streak_residuals = residuals[-streak_len:].tolist() if has_streak else []

    return {
        "has_streak": has_streak,
        "streak_length": streak_len,
        "streak_direction": "positive" if last_sign > 0 else "negative",
        "streak_residuals": [float(r) for r in streak_residuals],
        "last_residual": float(residuals[-1]),
    }


def exponential_smooth_correction(
    base_correction: float,
    streak_residuals: list[float],
    smoothing_factor: float = 0.3,
) -> float:
    """对残差修正项做指数平滑。

    当检测到连续同方向偏差时，用指数加权平均替代简单线性修正，
    给近期残差更高权重，减缓修正幅度避免过冲。

    Args:
        base_correction: 基础线性修正值（alpha + beta * last_residual）
        streak_residuals: 连续偏差期的残差值列表
        smoothing_factor: 指数平滑因子 (0, 1)，越小越平滑

    Returns:
        平滑后的修正值
    """
    if not streak_residuals:
        return base_correction

    # 指数加权平均：近期残差权重高
    weights = [(1 - smoothing_factor) ** i for i in range(len(streak_residuals))]
    weights.reverse()  # 最近的残差权重最大
    total_weight = sum(weights)
    if total_weight == 0:
        return base_correction

    weighted_residual = sum(w * r for w, r in zip(weights, streak_residuals)) / total_weight

    # 混合：50% 基础修正 + 50% 指数加权残差
    # 这样既保留线性修正的趋势信息，又加入指数平滑的稳定性
    smoothed = 0.5 * base_correction + 0.5 * weighted_residual
    return float(smoothed)


def apply_bias_aware_correction(
    aligned_predictions: pd.Series,
    actual: pd.Series,
    residual_series: pd.Series,
    alpha: float,
    beta: float,
    min_streak: int = 3,
    smoothing_factor: float = 0.3,
) -> tuple[pd.Series, dict[str, object]]:
    """应用偏差感知的残差修正。

    1. 计算基础线性修正（alpha + beta * prev_residual）
    2. 检测连续同方向偏差
    3. 如果有 streak，用指数平滑替代基础修正

    Args:
        aligned_predictions: 基础模型预测序列
        actual: 实际值序列
        residual_series: 残差序列
        alpha: 线性修正截距
        beta: 线性修正斜率
        min_streak: 触发平滑的最小连续期数
        smoothing_factor: 指数平滑因子

    Returns:
        (corrected_predictions, correction_info)
    """
    corrected = aligned_predictions.copy()
    ordered_dates = list(aligned_predictions.dropna().index)

    # 先检测末尾是否有连续偏差
    streak_info = detect_bias_streak(residual_series, min_streak=min_streak)

    prev_actual_residual = None
    streak_corrections: list[float] = []

    for date in ordered_dates:
        if date not in residual_series.index:
            continue
        if prev_actual_residual is None:
            prev_actual_residual = float(residual_series.loc[date])
            continue

        base_correction = float(alpha + beta * prev_actual_residual)

        # 检测当前位置是否有连续偏差 streak
        # 只对最后 min_streak 期应用指数平滑
        date_idx = ordered_dates.index(date)
        if streak_info["has_streak"] and date_idx >= len(ordered_dates) - streak_info["streak_length"]:
            # 在 streak 期间，用指数平滑
            if streak_info["streak_residuals"]:
                smoothed = exponential_smooth_correction(
                    base_correction,
                    streak_info["streak_residuals"],
                    smoothing_factor,
                )
                corrected.loc[date] = float(aligned_predictions.loc[date] + smoothed)
                streak_corrections.append(smoothed)
            else:
                corrected.loc[date] = float(aligned_predictions.loc[date] + base_correction)
        else:
            corrected.loc[date] = float(aligned_predictions.loc[date] + base_correction)

        prev_actual_residual = float(residual_series.loc[date])

    correction_info = {
        "bias_streak_detected": streak_info["has_streak"],
        "streak_length": streak_info["streak_length"],
        "streak_direction": streak_info["streak_direction"],
        "streak_residuals": streak_info["streak_residuals"],
        "smoothing_factor": smoothing_factor,
        "streak_corrections_applied": len(streak_corrections),
    }

    return corrected, correction_info
