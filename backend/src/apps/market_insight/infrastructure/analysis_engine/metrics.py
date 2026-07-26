"""
analysis_engine.metrics — 通用模型评估指标（纯函数）

两模块（Insight / Sktime）共用，不含业务逻辑和 IO。
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def calc_mape(actual: pd.Series, pred: pd.Series) -> float:
    """Mean Absolute Percentage Error (%)，忽略 actual=0 的行。"""
    aligned = pd.concat([actual.rename("a"), pred.rename("p")], axis=1).dropna()
    if aligned.empty:
        return np.nan
    mask = aligned["a"] != 0
    if mask.sum() == 0:
        return np.nan
    return float((np.abs((aligned["a"][mask] - aligned["p"][mask]) / aligned["a"][mask])).mean() * 100)


def calc_smape(actual: pd.Series, pred: pd.Series) -> float:
    """Symmetric Mean Absolute Percentage Error (%)."""
    aligned = pd.concat([actual.rename("a"), pred.rename("p")], axis=1).dropna()
    if aligned.empty:
        return np.nan
    denom = (np.abs(aligned["a"]) + np.abs(aligned["p"])) / 2
    mask = denom != 0
    if mask.sum() == 0:
        return np.nan
    return float((np.abs(aligned["a"][mask] - aligned["p"][mask]) / denom[mask]).mean() * 100)


def calc_mae(actual: pd.Series, pred: pd.Series) -> float:
    """Mean Absolute Error."""
    aligned = pd.concat([actual.rename("a"), pred.rename("p")], axis=1).dropna()
    return float(np.abs(aligned["a"] - aligned["p"]).mean()) if not aligned.empty else np.nan


def calc_rmse(actual: pd.Series, pred: pd.Series) -> float:
    """Root Mean Square Error."""
    aligned = pd.concat([actual.rename("a"), pred.rename("p")], axis=1).dropna()
    return float(np.sqrt(np.mean((aligned["a"] - aligned["p"]) ** 2))) if not aligned.empty else np.nan


def calc_mbe(actual: pd.Series, pred: pd.Series) -> float:
    """Mean Bias Error (实际 - 预测 的均值)。

    正值表示模型整体低估（实际更高），负值表示模型整体高估。
    与 MAE 不同，MBE 保留方向，可用于发现系统性偏差。
    """
    aligned = pd.concat([actual.rename("a"), pred.rename("p")], axis=1).dropna()
    return float((aligned["a"] - aligned["p"]).mean()) if not aligned.empty else np.nan


def calc_peak_deviation(actual: pd.Series, pred: pd.Series) -> float:
    """峰值偏差：回测期内的最大绝对误差（吨）。

    等价于 max(|actual - pred|)，衡量模型在历史样本外最坏情况下的
    单期偏离幅度，常用于业务最关心的高峰/旺季月份的可靠性评估。
    返回 NaN 表示无可用样本。
    """
    aligned = pd.concat([actual.rename("a"), pred.rename("p")], axis=1).dropna()
    if aligned.empty:
        return np.nan
    return float((aligned["a"] - aligned["p"]).abs().max())


def calc_exponential_decay_mape(
    actual: pd.Series,
    pred: pd.Series,
    decay: float = 0.85,
) -> float:
    """指数衰减 MAPE (%)，近期误差权重更高。

    递推公式：mape_t = decay * mape_{t-1} + (1 - decay) * |e_t|
    其中 e_t = (actual_t - pred_t) / actual_t。忽略 actual=0 的行。
    初始化使用前 3 期等权均值作为 mape_0；若有效数据不足 3 期则回退到等权 calc_mape。

    Args:
        actual: 实际值序列
        pred: 预测值序列
        decay: 衰减系数，越大则历史权重越高（默认 0.85）

    Returns:
        衰减 MAPE 百分比值
    """
    aligned = pd.concat([actual.rename("a"), pred.rename("p")], axis=1).dropna()
    if aligned.empty:
        return np.nan
    mask = aligned["a"] != 0
    if mask.sum() == 0:
        return np.nan
    valid = aligned[mask]
    errors = (valid["a"] - valid["p"]) / valid["a"]
    abs_errors = np.abs(errors).values
    n = len(abs_errors)
    if n < 3:
        return calc_mape(actual, pred)
    mape_t = float(abs_errors[:3].mean())
    for i in range(3, n):
        mape_t = decay * mape_t + (1 - decay) * abs_errors[i]
    return float(mape_t * 100)


def calc_segment_mape(
    actual: pd.Series,
    pred: pd.Series,
    windows: list[int] | None = None,
) -> dict[str, float | None]:
    """分段时间窗 MAPE (%)，按最近 N 期分别计算等权 MAPE。

    Args:
        actual: 实际值序列
        pred: 预测值序列
        windows: 时间窗列表，默认 [3, 6]

    Returns:
        字典，key 为 "recent_{N}"，value 为对应 MAPE 百分比或 None
    """
    if windows is None:
        windows = [3, 6]
    aligned = pd.concat([actual.rename("a"), pred.rename("p")], axis=1).dropna()
    result: dict[str, float | None] = {}
    for w in windows:
        tail = aligned.tail(w)
        valid = tail[tail["a"] != 0]
        if len(valid) < w or valid.empty:
            result[f"recent_{w}"] = None
        else:
            mape_val = float((np.abs((valid["a"] - valid["p"]) / valid["a"])).mean() * 100)
            result[f"recent_{w}"] = mape_val
    return result


def calc_trend_signal(
    actual: pd.Series,
    pred: pd.Series,
) -> str:
    """趋势信号：比较近 3 期、近 6 期与全期 MAPE 判断误差趋势。

    判定逻辑：
    - 近 3 期 MAPE < 近 6 期 MAPE - 1.0 → "improving"（改善）
    - 近 3 期 MAPE > 近 6 期 MAPE + 1.0 → "degrading"（恶化）
    - 否则 → "stable"（稳定）

    Args:
        actual: 实际值序列
        pred: 预测值序列

    Returns:
        "improving" / "stable" / "degrading"
    """
    seg = calc_segment_mape(actual, pred, windows=[3, 6])
    recent_3 = seg.get("recent_3")
    recent_6 = seg.get("recent_6")
    if recent_3 is None or recent_6 is None:
        return "stable"
    if recent_3 < recent_6 - 1.0:
        return "improving"
    if recent_3 > recent_6 + 1.0:
        return "degrading"
    return "stable"


def score_series(
    actual: pd.Series,
    predicted: pd.Series,
    decay: float = 0.0,
) -> dict[str, float | None | dict[str, float | None] | str]:
    """返回指标字典，兼容 BaseSktimeModel.score() 格式。

    当 decay=0 时行为与原版完全一致（等权 MAPE），保持向后兼容。
    当 decay>0 时额外计算指数衰减 MAPE。
    始终计算分段时间窗 MAPE 和趋势信号。

    Args:
        actual: 实际值序列
        predicted: 预测值序列
        decay: 衰减系数，0 表示不衰减（等权），>0 表示指数衰减

    Returns:
        包含 mae/rmse/mape（原有）及 decay_mape/segment_mape/trend_signal（新增）的字典
    """
    result: dict[str, float | None | dict[str, float | None] | str] = {
        "mae": calc_mae(actual, predicted),
        "rmse": calc_rmse(actual, predicted),
        "mape": calc_mape(actual, predicted),
    }
    if decay > 0:
        result["decay_mape"] = calc_exponential_decay_mape(actual, predicted, decay=decay)
    else:
        result["decay_mape"] = None
    result["segment_mape"] = calc_segment_mape(actual, predicted)
    result["trend_signal"] = calc_trend_signal(actual, predicted)
    return result
