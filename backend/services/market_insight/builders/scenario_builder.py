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


