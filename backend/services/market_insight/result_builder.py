"""
结果构建：国别份额、预测区间/情景/版本、历史表、主入口 calculate_market_insight
"""

from __future__ import annotations

import logging
import math
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .config import (
    get_market_insight_runtime_config,
    get_market_insight_source_config,
    load_forecast_versions,
)
from .constants import (
    COUNTRY_LABELS,
    COUNTRY_ORDER,
    DEFAULT_RUNTIME_CONFIG,
    ModelResult,
    SeriesDiagnostics,
    _json_safe,
)
from .excel_parser import (
    get_unused_excel_columns,
    get_used_excel_columns,
    prepare_monthly_dataset,
    rank_unused_columns,
    summarize_data_quality,
)
from .models import choose_total_model, get_last_failed_models, iterative_forecast
from .performance_logger import log_model_performance
from .stats import calc_mbe, calc_peak_deviation, calc_series_diagnostics

logger = logging.getLogger(__name__)

# ── 时间序列模型族判断 ──────────────────────────────────────────────────────
_TIME_SERIES_FAMILIES = frozenset(
    {
        "arima",
        "autoregressive",
        "seasonal_regression",
        "seasonal_baseline",
        "moving_average",
        "bridge",
        "residual_regression",
    }
)


# ── 模型列表构建 ─────────────────────────────────────────────────────────────
def _get_insight_name_map() -> dict[str, str]:
    """从注册器获取 key→label 映射（含 auto/recommended 外的所有注册模型）。"""
    from .registry import insight_registry

    return insight_registry.get_name_map()


def _build_available_models() -> list[dict[str, str]]:
    """从注册器构建可用模型列表，替代硬编码 MODEL_NAME_MAP。"""
    from .registry import insight_registry

    model_entries = insight_registry.list_models()
    return [
        {"label": "自动优选", "value": "auto"},
        {"label": "系统推荐", "value": "recommended"},
        *[{"label": m.label, "value": m.key} for m in model_entries],
    ]


# ── 国别 ─────────────────────────────────────────────────────────────────────
def calc_country_shares(monthly_df: pd.DataFrame, runtime_config: dict[str, Any]) -> pd.Series:
    window = int(runtime_config.get("country_share_window") or DEFAULT_RUNTIME_CONFIG["country_share_window"])
    country_cols = [c for c in COUNTRY_ORDER if c in monthly_df.columns]
    share_df = monthly_df[country_cols].tail(window).copy().dropna(how="all")
    if share_df.empty:
        return pd.Series(dtype=float)
    totals = share_df.sum(axis=1, min_count=1)
    share_df = share_df[totals > 0]
    totals = totals[totals > 0]
    if share_df.empty:
        return pd.Series(dtype=float)
    avg_share = share_df.div(totals, axis=0).mean(axis=0).clip(lower=0)
    return avg_share / avg_share.sum() if avg_share.sum() > 0 else pd.Series(dtype=float)


def allocate_country_forecast(total_forecast: float, shares: pd.Series) -> pd.Series:
    if shares.empty or np.isnan(total_forecast):
        return pd.Series(dtype=float)
    country_pred = (shares * total_forecast).round(0)
    diff = round(total_forecast - country_pred.sum())
    if diff != 0 and len(country_pred) > 0:
        country_pred.iloc[0] += diff
    return country_pred.sort_values(ascending=False)


# ── 表格构建 ──────────────────────────────────────────────────────────────────
def build_backtest_table(actual: pd.Series, candidates: list[ModelResult]) -> pd.DataFrame:
    table = pd.DataFrame(index=actual.index)
    table["actual"] = actual
    for model in candidates:
        table[model.model_name] = model.predictions.reindex(actual.index)
    return table.reset_index().rename(columns={"index": "date"})


def _safe_mbe(model: ModelResult, actual_series: pd.Series) -> float | None:
    """根据模型回测预测计算 MBE（实际 - 预测 的均值），NaN 兜底返回 None。"""
    try:
        pred = getattr(model, "predictions", None)
        if pred is None or len(pred) == 0:
            return None
        common_idx = pred.index.intersection(actual_series.index)
        if len(common_idx) == 0:
            return None
        actual_aligned = actual_series.loc[common_idx]
        pred_aligned = pred.loc[common_idx]
        value = calc_mbe(actual_aligned, pred_aligned)
        return None if (value is None or np.isnan(value)) else float(value)
    except Exception:
        return None


def _safe_peak_deviation(model: ModelResult, actual_series: pd.Series) -> float | None:
    """根据模型回测预测计算峰值偏差 max(|actual-pred|)，NaN 兜底返回 None。"""
    try:
        pred = getattr(model, "predictions", None)
        if pred is None or len(pred) == 0:
            return None
        common_idx = pred.index.intersection(actual_series.index)
        if len(common_idx) == 0:
            return None
        actual_aligned = actual_series.loc[common_idx]
        pred_aligned = pred.loc[common_idx]
        value = calc_peak_deviation(actual_aligned, pred_aligned)
        return None if (value is None or np.isnan(value)) else float(value)
    except Exception:
        return None


def _build_model_recommendation_metrics(
    candidates_map: dict[str, ModelResult], actual_series: pd.Series
) -> dict[str, dict[str, float | None]]:
    """计算每个候选模型的指标摘要（mape/mbe/peak_deviation），供 model_recommendations 卡片使用。"""
    summary: dict[str, dict[str, float | None]] = {}
    for key, model in candidates_map.items():
        mape = float(model.backtest_mape) if not np.isnan(model.backtest_mape) else None
        summary[key] = {
            "mape": mape,
            "mbe": _safe_mbe(model, actual_series),
            "peak_deviation": _safe_peak_deviation(model, actual_series),
        }
    return summary


def build_history_table(
    monthly_df: pd.DataFrame, history_periods: int, target_col: str = "total_import"
) -> list[dict[str, Any]]:
    history_cols = list(
        dict.fromkeys(
            [
                "date",
                target_col,
                "arrive_actual",
                "arrive_forecast_current",
                "arrive_forecast_next",
                "arrive_forecast_phase_next",
                "shipment_actual_total",
                "shipment_forecast_current_total",
                "shipment_forecast_next_total",
                "import_yoy",
                "frozen_import_total",
                "frozen_import_amount",
                "frozen_import_price",
                *[col for col in COUNTRY_ORDER if col in monthly_df.columns and col != target_col],
            ]
        )
    )
    history_cols = [col for col in history_cols if col == "date" or col in monthly_df.columns]
    history_df = monthly_df[history_cols].tail(history_periods).copy()
    history_df["month"] = history_df["date"].dt.strftime("%Y-%m")
    value_cols = [col for col in history_df.columns if col not in ["date", "month"]]
    rows: list[dict[str, Any]] = []
    for _, row in history_df.iterrows():
        row_values: dict[str, float | None] = {}
        for col in value_cols:
            val = row[col]
            # 必须用 item() 或显式标量检查，避免 Series 布尔歧义
            if pd.isna(val):
                row_values[col] = None
            else:
                try:
                    row_values[col] = float(val)
                except (ValueError, TypeError):
                    row_values[col] = None
        rows.append(
            {
                "month": row["month"],
                "values": row_values,
            }
        )
    return _json_safe(rows)


def infer_dynamic_field_group(field_name: str) -> tuple[str, str]:
    if "装船数量" in field_name:
        return "shipment", "装船数量"
    if "到港数量" in field_name and "下期预报" in field_name:
        return "arrival_next_phase_forecast", "到港数量·下期预报"
    if "到港数量" in field_name and "下月预报" in field_name:
        return "arrival_next_month_forecast", "到港数量·下月预报"
    if "到港数量" in field_name and "当月值" in field_name:
        return "arrival_current_forecast", "到港数量·当月预报"
    if "到港数量" in field_name:
        return "arrival", "到港数量"
    if "进口数量" in field_name:
        return "import", "进口数量"
    return "other", "其他字段"


def build_dynamic_field_payload(
    monthly_df: pd.DataFrame, mapping: dict[str, str], history_periods: int
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    source_to_alias = {value: key for key, value in mapping.items()}
    rows_df = monthly_df.tail(history_periods).copy()
    rows_df["month"] = rows_df["date"].dt.strftime("%Y-%m")
    fields: list[dict[str, Any]] = []
    groups: dict[str, dict[str, Any]] = {}
    for source_name in mapping.values():
        alias = source_to_alias.get(source_name)
        if alias is None or alias not in rows_df.columns:
            continue
        group_key, group_label = infer_dynamic_field_group(source_name)
        groups.setdefault(group_key, {"group_key": group_key, "group_label": group_label, "fields": []})
        groups[group_key]["fields"].append({"field_name": alias, "field_label": source_name})
        for _, row in rows_df[["month", alias]].iterrows():
            fields.append(
                {
                    "month": row["month"],
                    "field_name": alias,
                    "field_label": source_name,
                    "field_group": group_key,
                    "value": float(row[alias]) if pd.notna(row[alias]) else None,
                }
            )
    group_rows = []
    for group in groups.values():
        dedup = {item["field_name"]: item for item in group["fields"]}
        group_rows.append(
            {"group_key": group["group_key"], "group_label": group["group_label"], "fields": list(dedup.values())}
        )
    group_rows.sort(key=lambda item: item["group_label"])
    return _json_safe(group_rows), _json_safe(fields)


def _build_safe_dynamic_mapping(monthly_df: pd.DataFrame, mapping: dict[str, str]) -> dict[str, str]:
    return {
        alias: source_name for alias, source_name in mapping.items() if alias in monthly_df.columns and alias != "date"
    }


def build_forecast_breakdown_rows(
    monthly_df: pd.DataFrame,
    target_month: str,
    total_forecast: float,
    country_forecast: pd.Series,
    target_col: str = "total_import",
    target_label: str = "总计",
) -> list[dict[str, Any]]:
    last_row = monthly_df.iloc[-1]
    rows = [
        {
            "month": target_month,
            "country": target_col,
            "country_label": target_label,
            "actual_value": float(last_row.get(target_col)) if pd.notna(last_row.get(target_col)) else None,
            "forecast_value": float(total_forecast) if not np.isnan(total_forecast) else None,
        }
    ]
    for country in COUNTRY_ORDER:
        if country not in monthly_df.columns and country not in country_forecast.index:
            continue
        actual_value = last_row.get(country, np.nan)
        rows.append(
            {
                "month": target_month,
                "country": country,
                "country_label": COUNTRY_LABELS.get(country, country),
                "actual_value": float(actual_value) if pd.notna(actual_value) else None,
                "forecast_value": float(country_forecast.get(country, np.nan))
                if country in country_forecast.index
                else None,
            }
        )
    return _json_safe(rows)


def build_forecast_timeline(
    target_month: str,
    forecast_values: list[float],
    shares: pd.Series,
    target_col: str = "total_import",
    target_label: str = "总计",
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    start_period = pd.Period(target_month, freq="M")
    for idx, total in enumerate(forecast_values):
        month = (start_period + idx).strftime("%Y-%m")
        rows.append(
            {
                "month": month,
                "country": target_col,
                "country_label": target_label,
                "forecast_value": float(total),
            }
        )
        country_forecast = allocate_country_forecast(total, shares)
        for country, value in country_forecast.items():
            rows.append(
                {
                    "month": month,
                    "country": country,
                    "country_label": COUNTRY_LABELS.get(country, country),
                    "forecast_value": float(value),
                }
            )
    return _json_safe(rows)


def build_total_line_rows(
    monthly_df: pd.DataFrame,
    history_periods: int,
    forecast_timeline_rows: list[dict[str, Any]],
    target_col: str = "total_import",
    backtest_predictions: pd.Series | None = None,
) -> list[dict[str, Any]]:
    # 展示 history_periods 期历史数据（由 history_window 控制训练集区间）
    display_periods = history_periods
    history_df = monthly_df[["date", target_col]].tail(display_periods).copy()
    rows = [
        {
            "month": row["date"].strftime("%Y-%m"),
            "actual": float(row[target_col]) if pd.notna(row[target_col]) else None,
            "forecast": None,
            "forecast_style": None,
        }
        for _, row in history_df.iterrows()
    ]
    row_map = {row["month"]: row for row in rows}

    # Merge backtest fitted values into forecast field for historical months
    if backtest_predictions is not None and len(backtest_predictions) > 0:
        for idx, fitted_val in backtest_predictions.dropna().items():
            month = idx.strftime("%Y-%m") if isinstance(idx, pd.Timestamp) else str(idx)
            existing = row_map.get(month)
            if existing and existing["actual"] is not None:
                existing["forecast"] = float(fitted_val)

    for item in forecast_timeline_rows:
        if item["country"] != target_col:
            continue
        month = item["month"]
        existing = row_map.get(month)
        if existing:
            existing["forecast"] = item["forecast_value"]
            existing["forecast_style"] = "solid" if existing.get("actual") is not None else "dashed"
        else:
            row = {"month": month, "actual": None, "forecast": item["forecast_value"], "forecast_style": "dashed"}
            rows.append(row)
            row_map[month] = row
    rows.sort(key=lambda item: item["month"])
    return _json_safe(rows)


def build_country_line_rows(
    monthly_df: pd.DataFrame,
    history_periods: int,
    forecast_timeline_rows: list[dict[str, Any]],
    target_col: str = "total_import",
) -> list[dict[str, Any]]:
    # 展示 history_periods 期历史数据（由 history_window 控制）
    display_periods = history_periods
    history_df = (
        monthly_df[["date", *[country for country in COUNTRY_ORDER if country in monthly_df.columns]]]
        .tail(display_periods)
        .copy()
    )
    rows: list[dict[str, Any]] = []
    for _, row in history_df.iterrows():
        item = {"month": row["date"].strftime("%Y-%m")}
        for country in COUNTRY_ORDER:
            item[country] = float(row[country]) if country in history_df.columns and pd.notna(row[country]) else None
        rows.append(item)
    forecast_map: dict[str, dict[str, Any]] = {}
    for row in forecast_timeline_rows:
        forecast_map.setdefault(row["month"], {"month": row["month"]})
        if row["country"] != target_col:
            forecast_map[row["month"]][row["country"]] = row["forecast_value"]
    rows.extend(forecast_map.values())
    return _json_safe(rows)


def seasonal_decompose_series(series: pd.Series, runtime_config: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """季节分解 — 委托到共享分析引擎。"""
    from backend.services.analysis_engine.seasonal import decompose_series

    seasonal_period = int(runtime_config.get("seasonal_period") or DEFAULT_RUNTIME_CONFIG["seasonal_period"])
    seasonal_model = str(runtime_config.get("seasonal_model") or DEFAULT_RUNTIME_CONFIG["seasonal_model"])
    result = decompose_series(
        series=series,
        period=seasonal_period,
        model=seasonal_model,
        frequency="M",
        date_format="%Y-%m",
    )
    return result.to_insight_format()


def build_default_backcast_targets(monthly_df: pd.DataFrame, runtime_config: dict[str, Any]) -> list[str]:
    months = monthly_df["date"].dropna().dt.strftime("%Y-%m").tolist()
    if len(months) <= 1:
        return []
    backcast_count = int(
        runtime_config.get("default_backcast_count") or DEFAULT_RUNTIME_CONFIG["default_backcast_count"]
    )
    end_idx = max(len(months) - 1, 0)
    start_idx = max(end_idx - backcast_count, 0)
    return months[start_idx:end_idx]


def run_backcast_for_target(
    monthly_df: pd.DataFrame, model_mode: str, target_month: str, runtime_config: dict[str, Any]
) -> dict[str, Any]:
    min_train_size = int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"])
    target_period = pd.Period(target_month, freq="M")
    target_row = monthly_df[monthly_df["date"].dt.to_period("M") == target_period]
    if target_row.empty:
        return {
            "target_month": target_month,
            "train_end_month": None,
            "status": "missing",
            "message": "目标月份不在样本内",
        }
    target_idx = int(target_row.index[0])
    if target_idx < min_train_size:
        return {
            "target_month": target_month,
            "train_end_month": None,
            "status": "insufficient_history",
            "message": "目标月份之前的历史样本不足",
        }
    train_df = monthly_df.iloc[:target_idx].copy().reset_index(drop=True)
    train_end_month = train_df["date"].max().strftime("%Y-%m") if not train_df.empty else None
    selected_model, _, _, _ = choose_total_model(train_df, model_mode, runtime_config)
    forecast_value = iterative_forecast(train_df, selected_model, 1, runtime_config)[0]
    target_col = runtime_config.get("target_col", "total_import")
    actual_value = float(monthly_df.iloc[target_idx][target_col])
    return _json_safe(
        {
            "target_month": target_month,
            "train_end_month": train_end_month,
            "status": "ok",
            "selected_model": selected_model.model_name,
            "forecast_value": float(forecast_value),
            "actual_value": actual_value,
            "error": float(forecast_value - actual_value),
            "abs_error": float(abs(forecast_value - actual_value)),
            "ape": float(abs((forecast_value - actual_value) / actual_value) * 100) if actual_value else None,
        }
    )


def calc_confidence_level(model: ModelResult) -> str:
    mape = model.backtest_mape
    white_noise_pass = model.diagnostics.get("white_noise_pass")
    if not np.isnan(mape) and mape <= 5 and white_noise_pass == 1:
        return "高可信"
    if not np.isnan(mape) and mape <= 10:
        return "中可信"
    return "低可信"


def build_forecast_interval(
    total_forecast: float, model: ModelResult, confidence_level: str, runtime_config: dict[str, Any]
) -> dict[str, Any]:
    rmse = model.backtest_rmse if not np.isnan(model.backtest_rmse) else 0.0
    z_score = 1.64 if confidence_level == "高可信" else 1.96 if confidence_level == "中可信" else 2.58
    interval_min_ratio = float(runtime_config.get("interval_min_ratio") or DEFAULT_RUNTIME_CONFIG["interval_min_ratio"])
    confidence_map = runtime_config.get("interval_confidence_map") or DEFAULT_RUNTIME_CONFIG["interval_confidence_map"]
    spread = float(max(rmse * z_score, abs(total_forecast) * interval_min_ratio, 1.0))
    lower_bound = max(0.0, float(total_forecast - spread))
    upper_bound = float(total_forecast + spread)
    interval_width = upper_bound - lower_bound
    if total_forecast <= 0:
        uncertainty_level = "high"
    else:
        width_ratio = interval_width / total_forecast
        uncertainty_level = "low" if width_ratio <= 0.12 else "medium" if width_ratio <= 0.24 else "high"
    explanation = {
        "low": "预测区间较窄，说明近期波动相对可控，可作为较强经营参考。",
        "medium": "预测区间中等，建议把区间上沿与下沿同时纳入业务预案。",
        "high": "预测区间较宽，说明不确定性偏高，建议谨慎使用单点值。",
    }[uncertainty_level]
    return _json_safe(
        {
            "point_forecast": float(total_forecast),
            "lower_bound": lower_bound,
            "upper_bound": upper_bound,
            "confidence_level": confidence_map.get("high", 0.9)
            if confidence_level == "高可信"
            else confidence_map.get("medium", 0.8)
            if confidence_level == "中可信"
            else confidence_map.get("low", 0.95),
            "interval_width": float(interval_width),
            "uncertainty_level": uncertainty_level,
            "explanation": explanation,
        }
    )


def build_forecast_scenarios(
    total_forecast: float,
    interval_payload: dict[str, Any],
    runtime_config: dict[str, Any],
    target_col: str = "total_import",
) -> list[dict[str, Any]]:
    baseline_lower = float(interval_payload.get("lower_bound") or total_forecast)
    baseline_upper = float(interval_payload.get("upper_bound") or total_forecast)
    optimistic_pct = float(
        runtime_config.get("scenario_optimistic_pct") or DEFAULT_RUNTIME_CONFIG["scenario_optimistic_pct"]
    )
    pessimistic_pct = float(
        runtime_config.get("scenario_pessimistic_pct") or DEFAULT_RUNTIME_CONFIG["scenario_pessimistic_pct"]
    )
    optimistic_forecast = float(total_forecast * (1 + optimistic_pct))
    pessimistic_forecast = float(total_forecast * (1 + pessimistic_pct))
    optimistic_width = max(1.0, (baseline_upper - baseline_lower) * 0.9)
    pessimistic_width = max(1.0, (baseline_upper - baseline_lower) * 1.1)
    return _json_safe(
        [
            {
                "scenario_id": "baseline",
                "scenario_name": "基准情景",
                "scenario_type": "baseline",
                "parameter_changes": [],
                "result": {
                    "point_forecast": float(total_forecast),
                    "lower_bound": baseline_lower,
                    "upper_bound": baseline_upper,
                    "delta_vs_baseline": 0.0,
                },
                "summary": "维持当前模型设定与历史节奏，作为汇报与跟单的主参考情景。",
            },
            {
                "scenario_id": "optimistic",
                "scenario_name": "乐观情景",
                "scenario_type": "optimistic",
                "parameter_changes": [{"field": target_col, "change_type": "percent", "value": optimistic_pct}],
                "result": {
                    "point_forecast": optimistic_forecast,
                    "lower_bound": max(0.0, optimistic_forecast - optimistic_width / 2),
                    "upper_bound": optimistic_forecast + optimistic_width / 2,
                    "delta_vs_baseline": optimistic_forecast - float(total_forecast),
                },
                "summary": "用于评估上行需求或供给兑现更顺畅时，采购与承接节奏是否需要提前布局。",
            },
            {
                "scenario_id": "pessimistic",
                "scenario_name": "悲观情景",
                "scenario_type": "pessimistic",
                "parameter_changes": [{"field": target_col, "change_type": "percent", "value": pessimistic_pct}],
                "result": {
                    "point_forecast": pessimistic_forecast,
                    "lower_bound": max(0.0, pessimistic_forecast - pessimistic_width / 2),
                    "upper_bound": pessimistic_forecast + pessimistic_width / 2,
                    "delta_vs_baseline": pessimistic_forecast - float(total_forecast),
                },
                "summary": "用于评估下行风险、到港扰动或需求走弱时的保守经营预案。",
            },
        ]
    )


def build_forecast_version(
    effective_target_month: str,
    latest_actual_month: str,
    model_mode: str,
    history_window: int,
    horizon: int,
    total_model: ModelResult,
    forecast_interval: dict[str, Any],
    forecast_scenarios: list[dict[str, Any]],
    runtime_config: dict[str, Any],
) -> dict[str, Any]:
    created_at = pd.Timestamp.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    version_label = f"{effective_target_month}-{pd.Timestamp.utcnow().strftime('%Y%m%d%H%M%S')}"
    selected_lags = "/".join(str(item) for item in runtime_config.get("selected_feature_lags", [])) or "default"
    rolling_windows = "/".join(str(item) for item in runtime_config.get("feature_rolling_windows", [])) or "default"
    residual_enabled = "on" if runtime_config.get("residual_correction_enabled") else "off"
    ensemble_max = runtime_config.get("ensemble_max_models")
    parameter_digest = (
        f"mode={model_mode}; history={history_window}; horizon={horizon}; "
        f"lags={selected_lags}; rolling={rolling_windows}; "
        f"residual={residual_enabled}; ensemble={ensemble_max}"
    )
    return _json_safe(
        {
            "version_id": version_label,
            "version_label": version_label,
            "target_month": effective_target_month,
            "created_at": created_at,
            "data_cutoff_date": latest_actual_month,
            "model_summary": {
                "model_name": total_model.model_name,
                "horizon": horizon,
                "parameter_digest": parameter_digest,
            },
            "forecast_snapshot": {
                "point_forecast": float(total_model.forecast),
                "lower_bound": forecast_interval.get("lower_bound"),
                "upper_bound": forecast_interval.get("upper_bound"),
            },
            "scenario_snapshot": [
                {"scenario_id": item.get("scenario_id"), "point_forecast": item.get("result", {}).get("point_forecast")}
                for item in forecast_scenarios
            ],
            "adopted": False,
            "note": "当前为系统自动生成版本，可在后续版本管理能力中补充正式采纳标记。",
        }
    )


def build_saved_version_list(current_version: dict[str, Any], runtime_config: dict[str, Any]) -> list[dict[str, Any]]:
    current_id = current_version.get("version_id")
    version_list_limit = int(runtime_config.get("version_list_limit") or DEFAULT_RUNTIME_CONFIG["version_list_limit"])
    persisted = [item for item in load_forecast_versions() if item.get("version_id") != current_id]
    return _json_safe([current_version, *persisted][:version_list_limit])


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
    from .registry import insight_registry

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


def _build_market_insight_result(
    monthly_df: pd.DataFrame,
    used_columns: list[str],
    unused_columns: list[str],
    ranked_unused: pd.DataFrame,
    history_window: int,
    horizon: int,
    model_mode: str,
    target_month: str | None,
    backcast_targets: list[str] | None,
    seasonal_period: int,
    seasonal_model: str,
    source_config: dict[str, Any],
    quality: dict[str, Any],
    fallback_backcast_targets: list[str] | None = None,
    enabled_models: list[str] | None = None,
) -> dict[str, Any]:
    runtime_config = get_market_insight_runtime_config()
    target_col = runtime_config.get("target_col", "total_import")
    target_label = runtime_config.get("target_label", "总计")
    target_series_label = runtime_config.get("target_series_label", "总进口量")
    # ── 用 history_window 控制训练集区间 ─────────────────────────────
    if history_window and history_window > 0:
        train_df = monthly_df.tail(history_window).copy().reset_index(drop=True)
    else:
        train_df = monthly_df.copy()
    # ── min_train_size 依据历史窗口动态调整，而非固定值 ───────────────
    # 核心逻辑：min_train_size = ceil(history_window / 2)，最小 6
    # 这样窗口 12→要求 6，18→要求 9，24→要求 12，36→要求 18，48→要求 24
    backtest_n = len(train_df)
    dynamic_min_train_size = max(6, math.ceil(history_window / 2))
    runtime_config = {
        **runtime_config,
        "backtest_horizon": backtest_n,
        "min_train_size": dynamic_min_train_size,
    }
    if train_df[target_col].notna().sum() < dynamic_min_train_size:
        raise ValueError(
            f"月末正式总进口样本不足，当前历史窗口 {history_window} 期中有效样本 "
            f"{int(train_df[target_col].notna().sum())} 个，至少需要 {dynamic_min_train_size} 个。"
            f"请增大历史窗口或补充数据。"
        )

    series_diags = [
        calc_series_diagnostics(train_df[target_col], target_series_label),
        calc_series_diagnostics(train_df["arrive_actual"], "到港当期值合计"),
    ]
    total_model, all_models, model_recommendations, recommended_model_mode = choose_total_model(
        train_df, model_mode, runtime_config, enabled_models=enabled_models
    )
    actual_series = train_df.set_index("date")[target_col].dropna()
    # ── 给每条推荐项补 MAPE / MBE / 峰值偏差 ───────────────────────────────
    # 训练阶段就能拿到 candidates_map，但 choose_total_model 没回传，
    # 这里用 all_models + name_map 反查 key，给 model_recommendations 注入指标，
    # 前端系统推荐卡可直接渲染。
    #
    # 关键修复：之前单一通过 `_rec_label_to_key.get(_m.model_name)` 反查，
    #           若 ModelResult.model_name 与 registry.get_name_map() 的 label 不一致
    #           （如手动构造的 model_name 含前后空格、注册表中 label 改了/有重复），
    #           就匹配不到，metrics 永远是 None。 现在做多路兜底：
    #             1) 主路：label→key
    #             2) 兜底 1：原 model_name 当 key 用
    #             3) 兜底 2：若 _rec.get("value")（key）能直接命中 candidates 也算
    # 此外在 metrics 注入失败时降级为 None 而不是抛异常，避免整个 report 失败。
    try:
        from .registry import insight_registry as _rec_registry

        _rec_label_to_key = {v: k for k, v in _rec_registry.get_name_map().items()}
        _candidates_map_for_metrics: dict[str, ModelResult] = {}
        for _m in all_models:
            # 兜底 1：label 反查
            _k = _rec_label_to_key.get(_m.model_name, _m.model_name)
            # 兜底 2：model_name 自身作为 key
            if _k not in _candidates_map_for_metrics:
                _candidates_map_for_metrics[_k] = _m
            # 兜底 3：normalize 后的 model_name（去空白、匹配已注册 key）
            _k_norm = _m.model_name.strip() if isinstance(_m.model_name, str) else _m.model_name
            if _k_norm not in _candidates_map_for_metrics:
                _candidates_map_for_metrics[_k_norm] = _m
        _metric_summary = _build_model_recommendation_metrics(_candidates_map_for_metrics, actual_series)
        for _rec in model_recommendations:
            _val = _rec.get("value")
            # 多路查找：优先 value（key）→ 兜底用 label
            _metrics = _metric_summary.get(_val) or _metric_summary.get(_rec.get("label")) or {}
            # 进一步：若 metrics 全是 None，尝试从 candidates_map 直接用 model_name 拿
            if not any(_metrics.get(k) is not None for k in ("mape", "mbe", "peak_deviation")):
                _fallback_model = next(
                    (_cm for _cm in all_models if _cm.model_name == _rec.get("label") or _cm.model_name == _val),
                    None,
                )
                if _fallback_model is not None:
                    _metrics = {
                        "mape": (
                            float(_fallback_model.backtest_mape)
                            if not np.isnan(_fallback_model.backtest_mape)
                            else None
                        ),
                        "mbe": _safe_mbe(_fallback_model, actual_series),
                        "peak_deviation": _safe_peak_deviation(_fallback_model, actual_series),
                    }
            _rec["mape"] = _metrics.get("mape")
            _rec["mbe"] = _metrics.get("mbe")
            _rec["peak_deviation"] = _metrics.get("peak_deviation")
    except Exception:
        logger.exception("为 model_recommendations 注入 MBE/峰值偏差 失败，忽略")
    # ── MAPE 衰减指标补算 ────────────────────────────────────────────────────
    from backend.services.analysis_engine.metrics import score_series

    decay_rate = float(runtime_config.get("mape_decay_rate", 0.0)) if runtime_config.get("mape_decay_enabled") else 0.0
    if total_model.predictions is not None and len(total_model.predictions) > 0:
        extra_metrics = score_series(actual_series, total_model.predictions, decay=decay_rate)
        if extra_metrics.get("decay_mape") is not None:
            total_model.backtest_decay_mape = extra_metrics["decay_mape"]
        if extra_metrics.get("segment_mape") is not None:
            total_model.backtest_segment_mape = extra_metrics["segment_mape"]
        if extra_metrics.get("trend_signal") is not None:
            total_model.backtest_trend_signal = extra_metrics["trend_signal"]
    backtest_table = build_backtest_table(actual_series, all_models)
    shares = calc_country_shares(monthly_df, runtime_config)
    # 始终生成至少12期预测，前端通过 forecastHorizon 控制展示数量
    effective_horizon = max(horizon, 12)
    forecast_values = iterative_forecast(monthly_df, total_model, effective_horizon, runtime_config)
    total_model.forecast = float(forecast_values[0])
    # ── 性能日志（异步写入，异常不影响主流程）────────────────────────────────
    _log_performance_async(total_model, target_col, actual_series, series_diags, runtime_config)
    country_forecast = allocate_country_forecast(total_model.forecast, shares)

    # ── 每模型详细结果（供前端免训练切换展示）─────────────────────
    # 每个 enabled 模型都缓存一份「完整的展示数据」，这样前端切模型时可以直接
    # 从 modelDetailMap[modelKey] 拉出区间 / 走势图 / 国别份额 / 诊断图等，
    # 不需要重跑训练 / 也不需要再次调 /report。
    from .registry import insight_registry as _registry

    _name_map = _registry.get_name_map()
    _label_to_key = {v: k for k, v in _name_map.items()}
    model_detail_map: dict[str, dict[str, Any]] = {}
    # 缓存每模型的完整预测序列（effective_horizon 长），第二阶段填图表用
    _model_forecast_vals_cache: dict[str, list[float]] = {}
    for model in all_models:
        en_key = _label_to_key.get(model.model_name, model.model_name)
        try:
            # 注意：必须用 effective_horizon 而不是 horizon，
            # 否则和主模型 forecast_timeline_rows 长度对不上，前端切到该模型时走势图会少几期
            m_forecast_vals = iterative_forecast(monthly_df, model, effective_horizon, runtime_config)
            m_forecast = float(m_forecast_vals[0])
        except Exception:
            m_forecast = (
                float(model.predictions.iloc[-1])
                if model.predictions is not None and len(model.predictions) > 0
                else 0.0
            )
            m_forecast_vals = [m_forecast]
        m_country = allocate_country_forecast(m_forecast, shares)
        _model_forecast_vals_cache[en_key] = list(m_forecast_vals)
        model_detail_map[en_key] = {
            "model_key": en_key,
            "model_name": model.model_name,
            "forecast_value": m_forecast,
            "forecast_values_timeline": [float(v) for v in m_forecast_vals],
            "metrics": {
                "mape": float(model.backtest_mape) if not np.isnan(model.backtest_mape) else None,
                "mae": float(model.backtest_mae) if not np.isnan(model.backtest_mae) else None,
                "rmse": float(model.backtest_rmse) if not np.isnan(model.backtest_rmse) else None,
                "mbe": _safe_mbe(model, actual_series),
                "peak_deviation": _safe_peak_deviation(model, actual_series),
            },
            "country_forecast": m_country,
            "error_message": getattr(model, "error_message", None),
            "status": getattr(model, "status", "success"),
        }
    latest_date = monthly_df["date"].dropna().max()
    latest_actual_month = latest_date.strftime("%Y-%m")
    default_target_month = (latest_date + pd.offsets.MonthEnd(1)).strftime("%Y-%m")
    effective_target_month = target_month or default_target_month
    latest_period = latest_date.to_period("M")
    target_period = pd.Period(effective_target_month, freq="M")
    forecast_start_period = latest_period + 1
    forecast_start_month = forecast_start_period.strftime("%Y-%m")
    required_horizon = max(
        1, (target_period.year - latest_period.year) * 12 + (target_period.month - latest_period.month)
    )
    if len(forecast_values) < required_horizon:
        forecast_values = iterative_forecast(monthly_df, total_model, required_horizon, runtime_config)
    confidence_level = calc_confidence_level(total_model)
    forecast_interval = build_forecast_interval(total_model.forecast, total_model, confidence_level, runtime_config)
    forecast_scenarios = build_forecast_scenarios(
        total_model.forecast, forecast_interval, runtime_config, target_col=target_col
    )
    forecast_version = build_forecast_version(
        effective_target_month=effective_target_month,
        latest_actual_month=latest_actual_month,
        model_mode=model_mode,
        history_window=history_window,
        horizon=horizon,
        total_model=total_model,
        forecast_interval=forecast_interval,
        forecast_scenarios=forecast_scenarios,
        runtime_config=runtime_config,
    )
    saved_version_list = build_saved_version_list(forecast_version, runtime_config)
    summary_text = build_research_summary_text(
        total_model,
        country_forecast,
        series_diags,
        used_columns,
        unused_columns,
        quality["missing_by_column"],
        effective_target_month,
        confidence_level,
    )
    safe_mapping = _build_safe_dynamic_mapping(
        monthly_df,
        {
            target_col: target_series_label,
            "arrive_actual": "到港当期值合计",
            "brazil": "巴西进口数量",
            "argentina": "阿根廷进口数量",
            "uruguay": "乌拉圭进口数量",
            "usa": "美国进口数量",
            "australia": "澳大利亚进口数量",
            "new_zealand": "新西兰进口数量",
            "other_countries": "其他国家进口数量",
        },
    )
    history_rows = build_history_table(monthly_df, history_window, target_col)
    dynamic_field_groups, dynamic_field_rows = build_dynamic_field_payload(monthly_df, safe_mapping, history_window)
    forecast_breakdown_rows = build_forecast_breakdown_rows(
        monthly_df,
        forecast_start_month,
        total_model.forecast,
        country_forecast,
        target_col=target_col,
        target_label=target_label,
    )
    forecast_timeline_rows = build_forecast_timeline(
        forecast_start_month, forecast_values, shares, target_col=target_col, target_label=target_label
    )
    selected_model_interpretation = build_selected_model_interpretation(
        total_model, effective_target_month, confidence_level
    )
    decomposition = seasonal_decompose_series(monthly_df.set_index("date")[target_col], runtime_config)
    # 动态获取国家列：从 monthly_df 中提取 COUNTRY_ORDER 之外的非日期/非目标列
    _known_non_country = {
        "date",
        "year_month",
        "month_num",
        target_col,
        "arrive_actual",
        "arrive_forecast_current",
        "arrive_forecast_next",
        "arrive_forecast_phase_next",
        "shipment_actual_total",
        "shipment_forecast_current_total",
        "shipment_forecast_next_total",
        "country_sum",
        "other_countries",
        "shipment_gap",
        "arrive_gap",
    }
    _country_keys = [
        c
        for c in monthly_df.columns
        if c not in _known_non_country and monthly_df[c].dtype in (np.float64, np.int64, float, int)
    ]
    # 构建 source_labels：优先 COUNTRY_LABELS，再从数据库获取 region_name
    _source_labels = {target_col: target_label, **COUNTRY_LABELS}
    _missing_labels = [k for k in _country_keys if k not in _source_labels]
    if _missing_labels:
        try:
            import sqlite3

            from .history_table import _get_market_insight_db_path

            db_path = _get_market_insight_db_path()
            if db_path.exists():
                with sqlite3.connect(str(db_path), timeout=10) as _conn:
                    # P1-12: 预加载所有 region_name → 一次查询替代 N 次重复查询
                    _all_rows = _conn.execute(
                        """SELECT DISTINCT region_name FROM market_import_monthly
                        WHERE region_name IS NOT NULL AND region_name != '合计'
                        ORDER BY region_name"""
                    ).fetchall()
                    _reverse = {v: k for k, v in COUNTRY_LABELS.items() if k != "total_import"}
                    _region_map: dict[str, str] = {}
                    for (_rn,) in _all_rows:
                        _mapped_key = _reverse.get(_rn, _rn.lower().replace(" ", "_"))
                        _region_map[_mapped_key] = _rn
                    for _key in _missing_labels:
                        if _key in _region_map:
                            _source_labels[_key] = _region_map[_key]
                    # 仍未找到的，用 key 本身作为 label
                    for _key in _missing_labels:
                        if _key not in _source_labels:
                            _source_labels[_key] = _key
        except Exception as _exc:
            logger.exception("Suppressed error in result_builder")
            for _key in _missing_labels:
                _source_labels[_key] = _key
    seasonal_decomposition_map: dict[str, Any] = {
        target_col: {"source_name": target_col, "source_label": target_label, **decomposition}
    }
    for key in _country_keys:
        if key in monthly_df.columns and monthly_df[key].notna().sum() >= seasonal_period * 2:
            decomp = seasonal_decompose_series(monthly_df.set_index("date")[key], runtime_config)
            seasonal_decomposition_map[key] = {
                "source_name": key,
                "source_label": _source_labels.get(key, key),
                **decomp,
            }
    default_backcast_targets = fallback_backcast_targets or build_default_backcast_targets(monthly_df, runtime_config)
    available_actual_months = sorted(set(monthly_df["date"].dropna().dt.strftime("%Y-%m")))
    available_target_months = sorted(set(available_actual_months + [default_target_month]))
    effective_backcast_targets = (
        default_backcast_targets
        if backcast_targets is None
        else [item for item in backcast_targets if item in available_actual_months]
    )
    backcast_rows = [
        run_backcast_for_target(monthly_df, model_mode, item, runtime_config) for item in effective_backcast_targets
    ]
    bias_review_preview = build_bias_review_preview(backcast_rows, runtime_config)
    model_rows = [
        _json_safe(
            {
                "model_name": model.model_name,
                "backtest_mape": model.backtest_mape,
                "backtest_mae": model.backtest_mae,
                "backtest_rmse": model.backtest_rmse,
                "backtest_mbe": _safe_mbe(model, actual_series),
                "backtest_peak_deviation": _safe_peak_deviation(model, actual_series),
                "error_message": getattr(model, "error_message", None),
                "status": getattr(model, "status", "success"),
                **model.diagnostics,
            }
        )
        for model in all_models
    ]
    last_actual = monthly_df[target_col].dropna().iloc[-1]
    forecast_change = total_model.forecast - float(last_actual)

    # ── 第二阶段：用第一阶段缓存的 forecast_values_timeline，给每个模型补全图表数据 ──
    # 之所以分两阶段：effective_horizon / forecast_start_month / confidence_level /
    # shares 这些变量是在主流程里计算的，必须等主流程跑完才能喂给每模型。
    # 补全字段：
    #   forecast_timeline_rows → 预测时间线（前端 InsightOverviewTab）
    #   total_line_rows        → 进口量走势图（实际 + 拟合 + 预测）
    #   country_line_rows      → 国别份额走势图
    #   forecast_interval      → 预测区间（lower/upper/uncertainty_level）
    #   model_diagnostics      → 模型诊断图（残差直方图 / ACF / 相空间等）
    for _model in all_models:
        _en_key = _label_to_key.get(_model.model_name, _model.model_name)
        if _en_key not in model_detail_map:
            continue
        _m_vals = _model_forecast_vals_cache.get(_en_key) or [_model.forecast]
        try:
            _m_timeline_rows = build_forecast_timeline(
                forecast_start_month,
                _m_vals,
                shares,
                target_col=target_col,
                target_label=target_label,
            )
        except Exception:
            _m_timeline_rows = []
        try:
            _m_total_line_rows = build_total_line_rows(
                train_df,
                history_window,
                _m_timeline_rows,
                target_col,
                backtest_predictions=_model.predictions,
            )
        except Exception:
            _m_total_line_rows = []
        try:
            _m_country_line_rows = build_country_line_rows(
                train_df, history_window, _m_timeline_rows, target_col=target_col
            )
        except Exception:
            _m_country_line_rows = []
        try:
            _m_interval = build_forecast_interval(_model.forecast, _model, confidence_level, runtime_config)
        except Exception:
            _m_interval = {
                "point_forecast": float(_model.forecast),
                "lower_bound": float(_model.forecast),
                "upper_bound": float(_model.forecast),
                "confidence_level": 0.0,
                "interval_width": 0.0,
                "uncertainty_level": "high",
                "explanation": "区间估算失败",
            }
        try:
            _m_diagnostics = build_model_diagnostics(_model, actual_series, nlags=20)
        except Exception:
            logger.exception("calculate_market_insight: build_model_diagnostics 失败 model=%s key=%s",
                             _model.model_name, _en_key)
            # 即使诊断构建失败，也要为已知的时间序列族模型保留 is_time_series=True
            # 否则前端 hasAnyTimeSeriesDiagnostics（useMultiModelChartRenderer.ts:151）
            # 会因缺少该字段而隐藏整个多模型诊断区域
            _model_family = str(
                _registry.get_meta_map().get(_model.model_name, {}).get("family", "unknown")
            )
            _m_diagnostics = {
                "is_time_series": _model_family in _TIME_SERIES_FAMILIES,
                "model_family": _model_family,
            }
        # 序列化安全（pd.Timestamp / numpy 等转 python 原生）
        model_detail_map[_en_key]["forecast_timeline_rows"] = _json_safe(_m_timeline_rows)
        model_detail_map[_en_key]["total_line_rows"] = _json_safe(_m_total_line_rows)
        model_detail_map[_en_key]["country_line_rows"] = _json_safe(_m_country_line_rows)
        model_detail_map[_en_key]["forecast_interval"] = _json_safe(_m_interval)
        model_detail_map[_en_key]["model_diagnostics"] = _json_safe(_m_diagnostics)
    result = {
        "sourceConfig": source_config,
        "runtimeConfig": runtime_config,
        # ── 本次训练 backtest 失败的模型 key 列表（前端可展示给用户）──
        # 例如 ARIMA 族在某些边界数据下会失败；这里给用户透明的"为什么没结果"
        "failed_models": get_last_failed_models(),
        "controls": {
            "horizon": horizon,
            "model_mode": model_mode,
            "history_window": history_window,
            "target_month": forecast_start_month,
            "seasonal_period": seasonal_period,
            "seasonal_model": seasonal_model,
            "min_train_size": int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"]),
            "backtest_horizon": int(
                runtime_config.get("backtest_horizon") or DEFAULT_RUNTIME_CONFIG["backtest_horizon"]
            ),
            "rolling_mean_window": int(
                runtime_config.get("rolling_mean_window") or DEFAULT_RUNTIME_CONFIG["rolling_mean_window"]
            ),
            "country_share_window": int(
                runtime_config.get("country_share_window") or DEFAULT_RUNTIME_CONFIG["country_share_window"]
            ),
            "interval_min_ratio": float(
                runtime_config.get("interval_min_ratio") or DEFAULT_RUNTIME_CONFIG["interval_min_ratio"]
            ),
            "scenario_optimistic_pct": float(
                runtime_config.get("scenario_optimistic_pct") or DEFAULT_RUNTIME_CONFIG["scenario_optimistic_pct"]
            ),
            "scenario_pessimistic_pct": float(
                runtime_config.get("scenario_pessimistic_pct") or DEFAULT_RUNTIME_CONFIG["scenario_pessimistic_pct"]
            ),
            "feature_lag_options": runtime_config.get(
                "feature_lag_options", DEFAULT_RUNTIME_CONFIG["feature_lag_options"]
            ),
            "selected_feature_lags": runtime_config.get(
                "selected_feature_lags", DEFAULT_RUNTIME_CONFIG["selected_feature_lags"]
            ),
            "feature_rolling_windows": runtime_config.get(
                "feature_rolling_windows", DEFAULT_RUNTIME_CONFIG["feature_rolling_windows"]
            ),
            "feature_calendar_enabled": bool(
                runtime_config.get("feature_calendar_enabled", DEFAULT_RUNTIME_CONFIG["feature_calendar_enabled"])
            ),
            "feature_include_arrive": bool(
                runtime_config.get("feature_include_arrive", DEFAULT_RUNTIME_CONFIG["feature_include_arrive"])
            ),
            "feature_include_shipment": bool(
                runtime_config.get("feature_include_shipment", DEFAULT_RUNTIME_CONFIG["feature_include_shipment"])
            ),
            "feature_include_price": bool(
                runtime_config.get("feature_include_price", DEFAULT_RUNTIME_CONFIG["feature_include_price"])
            ),
            "residual_correction_enabled": bool(
                runtime_config.get("residual_correction_enabled", DEFAULT_RUNTIME_CONFIG["residual_correction_enabled"])
            ),
            "ensemble_max_models": int(
                runtime_config.get("ensemble_max_models") or DEFAULT_RUNTIME_CONFIG["ensemble_max_models"]
            ),
            "model_strategy": "recommended"
            if model_mode == "recommended"
            else "manual"
            if model_mode != "auto"
            else "auto",
            "recommended_model_mode": recommended_model_mode,
            "recommended_model_reason": model_recommendations[0]["reason"] if model_recommendations else None,
            "model_recommendations": model_recommendations,
            "chart_focus": runtime_config.get("chart_focus", DEFAULT_RUNTIME_CONFIG["chart_focus"]),
            "chart_metric_mode": runtime_config.get("chart_metric_mode", DEFAULT_RUNTIME_CONFIG["chart_metric_mode"]),
            "chart_show_forecast_band": bool(
                runtime_config.get("chart_show_forecast_band", DEFAULT_RUNTIME_CONFIG["chart_show_forecast_band"])
            ),
            "chart_show_country_share": bool(
                runtime_config.get("chart_show_country_share", DEFAULT_RUNTIME_CONFIG["chart_show_country_share"])
            ),
            "available_models": _build_available_models(),
            "available_horizons": runtime_config.get(
                "available_horizons", DEFAULT_RUNTIME_CONFIG["available_horizons"]
            ),
            "available_history_windows": runtime_config.get(
                "available_history_windows", DEFAULT_RUNTIME_CONFIG["available_history_windows"]
            ),
            "available_target_months": available_target_months,
            "available_backcast_months": available_actual_months,
            "available_seasonal_periods": runtime_config.get(
                "available_seasonal_periods", DEFAULT_RUNTIME_CONFIG["available_seasonal_periods"]
            ),
            "available_seasonal_models": [
                {"label": "加法模型", "value": "additive"},
                {"label": "乘法模型", "value": "multiplicative"},
            ],
            "default_backcast_targets": default_backcast_targets,
        },
        "summary": {
            "quality": {
                **quality,
                "decay_mape": total_model.backtest_decay_mape,
                "segment_mape": total_model.backtest_segment_mape,
                "trend_signal": total_model.backtest_trend_signal,
            },
            "selected_model": total_model.model_name,
            "target_month": forecast_start_month,
            "total_forecast": total_model.forecast,
            "confidence_level": confidence_level,
            "selected_model_metrics": {
                "mape": total_model.backtest_mape,
                "mae": total_model.backtest_mae,
                "rmse": total_model.backtest_rmse,
                "mbe": _safe_mbe(total_model, actual_series),
                "peak_deviation": _safe_peak_deviation(total_model, actual_series),
                **total_model.diagnostics,
                "decay_mape": total_model.backtest_decay_mape,
                "segment_mape": total_model.backtest_segment_mape,
                "trend_signal": total_model.backtest_trend_signal,
            },
            "country_forecast": country_forecast.to_dict(),
            "used_columns": used_columns,
            "unused_columns": unused_columns,
            "forecast_compare": {
                "previous_total_forecast": float(last_actual),
                "forecast_change": float(forecast_change),
            },
            "summary_text": summary_text,
        },
        "forecastInterval": forecast_interval,
        "forecastScenarios": forecast_scenarios,
        "forecastVersion": forecast_version,
        "forecastVersionList": saved_version_list,
        "biasReviewPreview": bias_review_preview,
        "forecastRows": [
            {
                "target_month": forecast_start_month,
                "country": country,
                "country_forecast": value,
            }
            for country, value in country_forecast.items()
        ],
        "modelRows": model_rows,
        "backtestRows": _json_safe(backtest_table.to_dict(orient="records")),
        "fieldUsageRows": _json_safe(
            pd.DataFrame(
                {
                    "used_columns": pd.Series(used_columns, dtype=object),
                    "unused_columns": pd.Series(unused_columns, dtype=object),
                }
            ).to_dict(orient="records")
        ),
        "unusedFieldRows": _json_safe(ranked_unused.to_dict(orient="records")),
        "archiveRows": [],
        "seriesDiagnostics": _json_safe([asdict(item) for item in series_diags]),
        "featurePool": [],
        "historyRows": history_rows,
        "dynamicFieldGroups": dynamic_field_groups,
        "dynamicFieldRows": dynamic_field_rows,
        "forecastBreakdownRows": forecast_breakdown_rows,
        "forecastTimelineRows": forecast_timeline_rows,
        "selectedModelInterpretation": _json_safe(selected_model_interpretation),
        "totalSeriesRows": build_total_line_rows(
            train_df, history_window, forecast_timeline_rows, target_col, backtest_predictions=total_model.predictions
        ),
        "countryStructureRows": build_country_line_rows(
            train_df, history_window, forecast_timeline_rows, target_col=target_col
        ),
        "seasonalDecomposition": decomposition,
        "seasonalDecompositionMap": seasonal_decomposition_map,
        "backcastRows": backcast_rows,
        "modelDetailMap": _json_safe(model_detail_map),
        "modelDiagnostics": build_model_diagnostics(total_model, actual_series, nlags=20),
    }
    return _json_safe(result)


# ══════════════════════════════════════════════════════════════════════════════
# 模型诊断图表数据构建
# ══════════════════════════════════════════════════════════════════════════════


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

    from .registry import insight_registry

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
        counts, bin_edges = np.histogram(res_vals, bins="auto")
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


def calculate_market_insight(
    horizon: int = 1,
    model_mode: str = "auto",
    history_window: int = 18,
    target_month: str | None = None,
    backcast_targets: list[str] | None = None,
    seasonal_period: int = 12,
    seasonal_model: str = "additive",
    model_params: dict[str, Any] | None = None,
    enabled_models: list[str] | None = None,
) -> dict[str, Any]:
    from .history_table import (
        _calculate_market_insight_from_sqlite,
        _get_available_history_sheets,
        _get_market_insight_db_path,
    )

    config = get_market_insight_source_config()
    data_source_mode = config.get("data_source_mode", "preset")
    selected_feature_columns = config.get("selected_feature_columns") or []
    get_market_insight_runtime_config()
    if horizon < 1 or horizon > 12:
        raise ValueError("预测期数仅支持 1-12 期")
    if history_window < 6 or history_window > 60:
        raise ValueError("历史窗口仅支持 6-60 期")
    if model_mode not in {"auto", "recommended", *_get_insight_name_map()}:
        raise ValueError("不支持的模型模式")

    target_col = get_market_insight_runtime_config().get("target_col", "total_import")

    # 预置模式 → 始终走 SQLite
    if data_source_mode == "preset":
        available_sheets = _get_available_history_sheets()
        if available_sheets:
            return _calculate_market_insight_from_sqlite(
                horizon=horizon,
                model_mode=model_mode,
                history_window=history_window,
                target_month=target_month,
                backcast_targets=backcast_targets,
                seasonal_period=seasonal_period,
                seasonal_model=seasonal_model,
                selected_feature_columns=selected_feature_columns or None,
                enabled_models=enabled_models,
            )
        # 增强诊断：在错误信息里附带 data_source_mode / DB 路径 / DB 行数 / 数据源列表，
        # 方便用户/运维在日志中直接定位根因。
        db_path = _get_market_insight_db_path()
        db_exists = db_path.exists()
        db_size = db_path.stat().st_size if db_exists else 0
        detail_count: int | None = None
        try:
            import sqlite3 as _sqlite

            with _sqlite.connect(db_path, timeout=10) as _c:
                detail_count = _c.execute("SELECT COUNT(*) FROM market_import_monthly").fetchone()[0]
        except Exception as _exc:  # noqa: BLE001
            detail_count = None
        raise FileNotFoundError(
            "预置模式：SQLite 中无历史数据，请先在「数据」菜单上传牛肉进口数据。"
            f" data_source_mode={data_source_mode!r} db_path={db_path} "
            f"db_exists={db_exists} db_size={db_size} rows={detail_count}"
        )

    # 自定义模式 → 从上传的 Excel 读取（不写 SQLite）
    data_file_path = Path(str(config.get("excel_path", ""))).expanduser().resolve()
    if not data_file_path.exists():
        raise FileNotFoundError(f"自定义模式：未找到上传的 Excel 文件（{data_file_path}），请先上传")

    try:
        from .excel_parser import build_dataset, pick_columns, read_ifind_raw

        raw = read_ifind_raw(data_file_path)
        full_df = build_dataset(raw)
        mapping = pick_columns(full_df)
    except Exception as exc:
        raise ValueError(f"Excel 读取失败：{exc}") from exc

    required = {target_col}
    missing = required - set(mapping.keys())
    if missing:
        raise ValueError(f"Excel 中缺少目标列映射：{missing}")
    if target_month:
        latest_period = full_df["date"].dropna().max().to_period("M") if not full_df["date"].dropna().empty else None
        target_period = pd.Period(target_month, freq="M")
        in_history = target_month in full_df["date"].dropna().dt.strftime("%Y-%m").tolist()
        in_window = latest_period is not None and latest_period - 12 <= target_period <= latest_period + 12
        if not in_history and not in_window:
            raise ValueError(f"目标月份不在可选范围内：{target_month}")
    used_columns = get_used_excel_columns(mapping)
    unused_columns = get_unused_excel_columns(raw, used_columns)
    ranked_unused = rank_unused_columns(unused_columns)
    monthly_df = prepare_monthly_dataset(full_df, mapping)
    # ── 自定义模式：按 selected_feature_columns 过滤 ─────────────────────
    if selected_feature_columns:
        keep = ["date", target_col] + [c for c in selected_feature_columns if c in monthly_df.columns]
        monthly_df = monthly_df[[c for c in keep if c in monthly_df.columns]]
        used_columns = [c for c in used_columns if c in monthly_df.columns]
    quality = summarize_data_quality(full_df, monthly_df)
    source_config = get_market_insight_source_config()
    return _build_market_insight_result(
        monthly_df=monthly_df,
        used_columns=used_columns,
        unused_columns=unused_columns,
        ranked_unused=ranked_unused,
        history_window=history_window,
        horizon=horizon,
        model_mode=model_mode,
        target_month=target_month,
        backcast_targets=backcast_targets,
        seasonal_period=seasonal_period,
        seasonal_model=seasonal_model,
        source_config=source_config,
        quality=quality,
    )


# ── 性能日志辅助 ─────────────────────────────────────────────────────────────
def _log_performance_async(
    total_model: ModelResult,
    target_col: str,
    actual_series: pd.Series,
    series_diags: list[SeriesDiagnostics],
    runtime_config: dict[str, Any],
) -> None:
    """提取诊断指标，写入 model_performance_log（异常静默）。"""
    try:
        import threading

        main_diag = series_diags[0] if series_diags else None
        data_points = int(actual_series.notna().sum()) if actual_series is not None else 0
        seasonal_strength: float | None = None
        trend_strength: float | None = None
        if main_diag is not None:
            trend_strength = float(main_diag.trend_r2) if not np.isnan(main_diag.trend_r2) else None
            # 用一阶自相关近似季节性强度
            s = actual_series.dropna()
            if len(s) >= 14:
                try:
                    seasonal_strength = float(abs(s.autocorr(lag=12)))
                    if np.isnan(seasonal_strength):
                        seasonal_strength = None
                except Exception as _exc:
                    logger.exception("Suppressed error in result_builder")
                    pass

        def _write() -> None:
            log_model_performance(
                model=total_model,
                target_col=target_col,
                data_points=data_points,
                seasonal_strength=seasonal_strength,
                trend_strength=trend_strength,
                runtime_config=runtime_config,
            )

        threading.Thread(target=_write, daemon=True).start()
    except Exception as _exc:
        logger.exception("Suppressed error in result_builder")
        pass
