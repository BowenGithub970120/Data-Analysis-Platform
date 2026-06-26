from __future__ import annotations

import logging
import math
from dataclasses import asdict
from typing import Any

import numpy as np
import pandas as pd

from ..constants import *
from ..constants import _json_safe  # noqa: F401
from ..stats import *
from ..models import *
from ..config import *
from ..excel_parser import *
from ..performance_logger import *

logger = logging.getLogger(__name__)

# 时间序列模型族（用于判断是否显示时间序列诊断图）
_TIME_SERIES_FAMILIES = {
    "arima",
    "autoregressive",
    "seasonal_regression",
    "moving_average",
    "seasonal_baseline",
    "ensemble",
}

def build_bias_review_preview(
    backcast_rows: list[dict[str, Any]], runtime_config: dict[str, Any]
) -> list[dict[str, Any]]:
    preview_rows: list[dict[str, Any]] = []
    bias_preview_limit = int(runtime_config.get("bias_preview_limit") or DEFAULT_RUNTIME_CONFIG["bias_preview_limit"])
    for row in backcast_rows:
        if row.get("status") != "ok":
            continue
        error_value = row.get("error")
        abs_error_value = row.get("abs_error")
        if error_value is None or abs_error_value is None:
            continue
        numeric_error = float(error_value)
        direction = "over" if numeric_error > 0 else "under" if numeric_error < 0 else "flat"
        root_cause = (
            "模型高估，需复核上行假设是否过强"
            if direction == "over"
            else "模型低估，需复核需求或供给兑现是否超预期"
            if direction == "under"
            else "预测与实际基本一致，可继续观察稳定性"
        )
        preview_rows.append(
            {
                "target_month": row.get("target_month"),
                "version_id": f"backcast-{row.get('target_month')}",
                "model_name": row.get("selected_model") or "—",
                "predicted_value": row.get("forecast_value"),
                "actual_value": row.get("actual_value"),
                "error_value": numeric_error,
                "abs_error_value": float(abs_error_value),
                "ape": row.get("ape"),
                "direction": direction,
                "root_causes": [root_cause],
                "notes": row.get("message") or "基于历史目标月自动生成的复盘预览。",
            }
        )
    return _json_safe(preview_rows[:bias_preview_limit])


def build_selected_model_interpretation(
    total_model: ModelResult, target_month: str, confidence_level: str
) -> dict[str, Any]:
    diagnostics = total_model.diagnostics
    from ..registry import insight_registry

    _meta_map = insight_registry.get_meta_map()
    model_meta = _meta_map.get(total_model.model_name, {"family": "unknown", "uses_autoregression": False})
    bullets = [
        f"入选模型：{total_model.model_name}，用于预测 {target_month} 总进口量。",
        f"模型族：{model_meta['family']}；是否使用自回归：{('是' if model_meta['uses_autoregression'] else '否')}。",
        f"样本外误差表现：MAPE {total_model.backtest_mape:.2f}%，"
        f"MAE {total_model.backtest_mae:,.0f} 吨，"
        f"RMSE {total_model.backtest_rmse:,.0f} 吨。",
        f"当前可信度判断：{confidence_level}。",
    ]
    for item in diagnostics.get("parameter_explanations", []):
        bullets.append(f"参数 {item['name']}={item['value']}：{item['meaning']}")
    return {
        "title": f"{total_model.model_name} 模型解读",
        "summary": "该解读帮助快速理解当前入选模型的模型家族、参数意义、是否使用自回归以及结果可靠性。",
        "bullets": bullets,
    }


def build_research_summary_text(
    total_model: ModelResult,
    country_forecast: pd.Series,
    series_diags: list[SeriesDiagnostics],
    used_columns: list[str],
    unused_columns: list[str],
    missing_by_column: dict[str, int],
    target_month: str,
    confidence_level: str,
) -> str:
    stationarity_line = "；".join([f"{d.name}近似平稳={d.approx_stationary}" for d in series_diags])
    country_text = (
        "、".join([f"{COUNTRY_LABELS.get(k, k)}{v:,.0f}吨" for k, v in country_forecast.head(4).items()])
        if not country_forecast.empty
        else "国别分配样本不足"
    )
    missing_field_count = sum(1 for value in missing_by_column.values() if value > 0)
    missing_value_count = sum(int(value) for value in missing_by_column.values())
    return (
        f"【核心结论】入选模型为{total_model.model_name}，预测{target_month}牛肉总进口量为{total_model.forecast:,.0f}吨，可信度{confidence_level}。"
        f"【统计诊断】{stationarity_line}。【国别分配】主要分配为{country_text}。"
        f"【数据使用】已映射字段{len(used_columns)}个，未纳入当前模型字段{len(unused_columns)}个，存在缺失的字段{missing_field_count}个，累计缺失值{missing_value_count}个。"
    )


def build_model_diagnostics(
    total_model: ModelResult,
    actual_series: pd.Series,
    nlags: int = 20,
) -> dict[str, Any]:
    """
    聚合计算模型诊断图表所需全部数据（直方图、KDE、ACF/PACF、相空间等）。

    Args:
        total_model: 入选模型结果
        actual_series: 实际观测序列（含日期索引）
        nlags: ACF/PACF 最大滞后阶数

    Returns:
        dict 可直接序列化为前端 ModelDiagnosticsData
    """
    from backend.services.analysis_engine.diagnostics import (
        compute_phase_space as _compute_phase_space,
    )
    from backend.services.analysis_engine.trend import calc_acf_pacf as _calc_acf_pacf

    from ..registry import insight_registry

    # ── 模型族判断 ──────────────────────────────────────────────────────────
    meta_map = insight_registry.get_meta_map()
    model_meta = meta_map.get(total_model.model_name, {"family": "unknown", "uses_autoregression": False})
    model_family = str(model_meta.get("family", "unknown"))
    is_time_series = model_family in _TIME_SERIES_FAMILIES

    residuals = (
        total_model.residuals.dropna().astype(float) if hasattr(total_model, "residuals") else pd.Series(dtype=float)
    )
    predictions = (
        total_model.predictions.dropna().astype(float)
        if hasattr(total_model, "predictions")
        else pd.Series(dtype=float)
    )

    # 样本量不足时仍设置为时间序列族但返回空数组
    n = len(residuals)

    # ── 残差直方图 ──────────────────────────────────────────────────────────
    hist_bins: list[float] = []
    hist_counts: list[int] = []
    kde_x: list[float] = []
    kde_y: list[float] = []

    if n >= 4:
        res_vals = residuals.values
        # 限制 bin 数量避免极端数据导致 numpy 分配超量内存
        n_bins = min(30, max(5, int(np.sqrt(n))))
        counts, bin_edges = np.histogram(res_vals, bins=n_bins)
        hist_bins = [float(b) for b in bin_edges.tolist()]
        hist_counts = [int(c) for c in counts.tolist()]

        # KDE with Scott's Rule: bandwidth = n^(-1/5) * std
        std_val = float(np.std(res_vals)) or 1.0
        bw = float(n ** (-0.2) * std_val)
        x_min = float(np.min(res_vals)) - 3 * bw
        x_max = float(np.max(res_vals)) + 3 * bw
        grid = np.linspace(x_min, x_max, 100)
        kde_x = [float(v) for v in grid.tolist()]

        # Gaussian kernel density estimation
        kde_vals = np.zeros_like(grid)
        for r in res_vals:
            kde_vals += np.exp(-0.5 * ((grid - r) / bw) ** 2)
        kde_vals /= n * bw * np.sqrt(2 * np.pi)
        kde_y = [float(v) for v in kde_vals.tolist()]

    # ── 残差日期 ────────────────────────────────────────────────────────────
    residual_dates: list[str] = []
    if len(residuals) > 0 and residuals.index is not None:
        for idx in residuals.index:
            if isinstance(idx, pd.Timestamp):
                residual_dates.append(idx.strftime("%Y-%m"))
            else:
                residual_dates.append(str(idx))

    # ── 残差 ACF / PACF ─────────────────────────────────────────────────────
    r_acf_vals: list[float] = []
    r_pacf_vals: list[float] = []
    r_acf_lags: list[int] = []
    n_resid = len(residuals)
    ci_val = 1.96 / np.sqrt(n_resid) if n_resid > 0 else 0.0

    if n >= 4:
        r_acf_lags, r_acf_vals, _, r_pacf_vals = _calc_acf_pacf(residuals, nlags=nlags)

    residual_acf_lags = r_acf_lags
    residual_acf_values = r_acf_vals
    residual_acf_ci_upper = [ci_val] * len(r_acf_vals)
    residual_acf_ci_lower = [-ci_val] * len(r_acf_vals)

    # ── 原始序列 ACF / PACF ──────────────────────────────────────────────────
    s_clean = actual_series.dropna().astype(float)
    s_acf_lags: list[int] = []
    s_acf_vals: list[float] = []
    s_pacf_lags: list[int] = []
    s_pacf_vals: list[float] = []

    if len(s_clean) >= 4:
        s_acf_lags, s_acf_vals, s_pacf_lags, s_pacf_vals = _calc_acf_pacf(s_clean, nlags=nlags)

    # ── 滚动预测绝对误差 ────────────────────────────────────────────────────
    rolling_ae_months: list[str] = []
    rolling_ae_values: list[float] = []
    rolling_ae_mae: float = 0.0

    if len(predictions) > 0 and len(actual_series) > 0:
        common_idx = predictions.index.intersection(actual_series.index)
        if len(common_idx) > 0:
            ae_series = (predictions.loc[common_idx] - actual_series.loc[common_idx]).abs()
            for idx, val in ae_series.items():
                month_str = idx.strftime("%Y-%m") if isinstance(idx, pd.Timestamp) else str(idx)
                rolling_ae_months.append(month_str)
                rolling_ae_values.append(float(val) if not np.isnan(val) else 0.0)
            rolling_ae_mae = float(ae_series.mean()) if len(ae_series) > 0 else 0.0

    # ── 相空间散点 ──────────────────────────────────────────────────────────
    phase_x, phase_y, phase_slope, phase_intercept = _compute_phase_space(actual_series)

    # ── 滞后项系数提取 ──────────────────────────────────────────────────────
    # 优先读取统一标准化格式：diagnostics["coefficients"] = [{"name", "value", "std_err", "category"}]
    # 由各模型在 backtest 末尾通过 diagnostics_coefficients.py 填充
    lag_coefficients: list[dict[str, Any]] = []
    diags = total_model.diagnostics if hasattr(total_model, "diagnostics") else {}
    coefficients = diags.get("coefficients") or []

    for i, c in enumerate(coefficients):
        se = float(c.get("std_err", 0.0))
        val = float(c.get("value", 0.0))
        lag_coefficients.append(
            {
                "lag": c.get("lag", i + 1),
                "name": c.get("name", f"Lag {i + 1}"),
                "coef": val,
                "ci_lower": round(val - 2 * se, 6),
                "ci_upper": round(val + 2 * se, 6),
                "category": c.get("category", "feature"),
            }
        )

    # ── 残差序列 ────────────────────────────────────────────────────────────
    residual_values: list[float] = []
    if n > 0:
        residual_values = [float(v) if not np.isnan(v) else 0.0 for v in residuals.values]

    # ── 预测值序列（供 Bootstrap 端点使用）───────────────────────────────────
    prediction_dates: list[str] = []
    prediction_values: list[float] = []
    if len(predictions) > 0:
        for idx in predictions.index:
            prediction_dates.append(idx.strftime("%Y-%m") if isinstance(idx, pd.Timestamp) else str(idx))
        prediction_values = [float(v) if not np.isnan(v) else 0.0 for v in predictions.values]

    # ── Bootstrap 预测置信区间（§4 图表数据；全部 15 个模型都算）─────────────
    # 之前需要前端单独调 /diagnostics-bootstrap；现在在训练阶段直接算出来，
    # 缓存到 model_diagnostics.bootstrap_*，多模型叠加图同图对比。
    # n_iterations 降到 100（而非 200），因为 15 模型 × 100 轮 ≈ 1500 轮采样，
    # 单模型耗时 < 1s；总耗时仍可接受。
    bootstrap_months: list[str] = []
    bootstrap_point: list[float] = []
    bootstrap_lower: list[float] = []
    bootstrap_upper: list[float] = []
    bootstrap_confidence: float = 0.95
    bootstrap_n_iterations: int = 0
    try:
        from backend.services.analysis_engine.diagnostics import (
            bootstrap_residuals as _bootstrap_residuals,
        )

        if len(residuals) >= 2 and len(predictions) >= 2:
            _bs = _bootstrap_residuals(
                residuals=residuals,
                predictions=predictions,
                n_iterations=100,
            )
            bootstrap_months = [str(v) for v in (_bs.get("months") or [])]
            bootstrap_point = [float(v) for v in (_bs.get("point_forecast") or [])]
            bootstrap_lower = [float(v) for v in (_bs.get("lower_band") or [])]
            bootstrap_upper = [float(v) for v in (_bs.get("upper_band") or [])]
            bootstrap_confidence = float(_bs.get("confidence_level") or 0.95)
            bootstrap_n_iterations = int(_bs.get("n_iterations") or 100)
    except Exception:
        # Bootstrap 失败不阻塞整体诊断；返回空数组，图表层 isEmpty 检测后显示占位
        logger.exception("build_model_diagnostics: bootstrap 失败 model=%s", total_model.model_name)

    result: dict[str, Any] = {
        "model_family": model_family,
        "is_time_series": is_time_series,
        "residuals": residual_values,
        "residual_dates": residual_dates,
        "residual_histogram_bins": hist_bins,
        "residual_histogram_counts": hist_counts,
        "residual_kde_x": kde_x,
        "residual_kde_y": kde_y,
        "residual_acf_lags": residual_acf_lags,
        "residual_acf_values": residual_acf_values,
        "residual_acf_ci_upper": residual_acf_ci_upper,
        "residual_acf_ci_lower": residual_acf_ci_lower,
        "rolling_ae_months": rolling_ae_months,
        "rolling_ae_values": rolling_ae_values,
        "rolling_ae_mae": rolling_ae_mae,
        "series_acf_lags": s_acf_lags,
        "series_acf_values": s_acf_vals,
        "series_pacf_lags": s_pacf_lags,
        "series_pacf_values": s_pacf_vals,
        "phase_space_x": phase_x,
        "phase_space_y": phase_y,
        "phase_space_regression_slope": phase_slope,
        "phase_space_regression_intercept": phase_intercept,
        "lag_coefficients": lag_coefficients,
        # 供 /diagnostics-bootstrap 端点消费
        "prediction_dates": prediction_dates,
        "prediction_values": prediction_values,
        # §4 Bootstrap 预测置信区间（多模型叠加图）
        "bootstrap_months": bootstrap_months,
        "bootstrap_point_forecast": bootstrap_point,
        "bootstrap_lower_band": bootstrap_lower,
        "bootstrap_upper_band": bootstrap_upper,
        "bootstrap_confidence_level": bootstrap_confidence,
        "bootstrap_n_iterations": bootstrap_n_iterations,
    }

    return _json_safe(result)


