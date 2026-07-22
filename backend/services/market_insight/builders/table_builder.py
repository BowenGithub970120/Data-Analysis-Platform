from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

from ..constants import COUNTRY_LABELS, COUNTRY_ORDER, _json_safe
from ..models import ModelResult
from ..stats import calc_mbe, calc_peak_deviation

logger = logging.getLogger(__name__)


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
    except Exception as e:
        logger.exception("Unexpected error in table_builder")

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
    except Exception as e:
        logger.exception("Unexpected error in table_builder")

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
