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


