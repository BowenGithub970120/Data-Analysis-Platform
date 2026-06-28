from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from ..config import DEFAULT_RUNTIME_CONFIG
from ..constants import COUNTRY_LABELS, COUNTRY_ORDER, _json_safe
from ..models import choose_total_model, iterative_forecast

logger = logging.getLogger(__name__)

def build_forecast_timeline(
    target_month: str,
    forecast_values: list[float],
    shares: pd.Series,
    target_col: str = "total_import",
    target_label: str = "总计",
) -> list[dict[str, Any]]:
    from ..orchestrator import allocate_country_forecast  # 延迟导入避免循环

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
        month = item["month"]
        # 新格式: item["forecast"] 是总预测值; 老格式: item["country"]==target_col 时取 forecast_value
        forecast_val = item.get("forecast", item.get("forecast_value")) if item.get("country", target_col) == target_col else item.get("forecast_value")
        if forecast_val is None:
            continue
        existing = row_map.get(month)
        if existing:
            existing["forecast"] = float(forecast_val)
            existing["forecast_style"] = "solid" if existing.get("actual") is not None else "dashed"
        else:
            row = {"month": month, "actual": None, "forecast": float(forecast_val), "forecast_style": "dashed"}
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
        month = row["month"]
        forecast_map.setdefault(month, {"month": month})
        # 新格式: 每行包含所有国家的列; 老格式: 每行一个 country/forecast_value
        if "country" in row:
            if row["country"] != target_col:
                forecast_map[month][row["country"]] = row["forecast_value"]
        else:
            for ck in COUNTRY_ORDER:
                if ck in row and row[ck] is not None:
                    forecast_map[month][ck] = float(row[ck])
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


