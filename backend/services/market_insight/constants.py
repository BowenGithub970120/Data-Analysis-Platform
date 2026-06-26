"""
常量、数据结构与通用工具函数
"""

from __future__ import annotations

import os
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

# ── 超参默认值 ───────────────────────────────────────────────────────────────
MIN_TRAIN_SIZE = 12  # 默认最小训练样本数，实际运行时由 history_window 动态计算（ceil(hw/2), min 6）
BACKTEST_HORIZON = 18
ROLLING_MEAN_WINDOW = 6

COUNTRY_ORDER = ["brazil", "argentina", "uruguay", "new_zealand", "australia", "usa", "other_countries"]

# ── 自下而上分国预测的9国列表 ──
BOTTOM_UP_COUNTRIES = [
    "brazil",
    "argentina",
    "uruguay",
    "australia",
    "new_zealand",
    "usa",
    "chile",
    "bolivia",
    "other_countries",
]
BOTTOM_UP_COUNTRY_LABELS = {
    "brazil": "巴西",
    "argentina": "阿根廷",
    "uruguay": "乌拉圭",
    "australia": "澳大利亚",
    "new_zealand": "新西兰",
    "usa": "美国",
    "chile": "智利",
    "bolivia": "玻利维亚",
    "other_countries": "其他国家",
}
COUNTRY_LABELS = {
    "brazil": "巴西",
    "argentina": "阿根廷",
    "uruguay": "乌拉圭",
    "new_zealand": "新西兰",
    "australia": "澳大利亚",
    "usa": "美国",
    "other_countries": "其他国家",
    "total_import": "总计",
}
MODEL_NAME_MAP = {
    "auto": "自动优选",
    "recommended": "系统推荐",
    # 其余模型条目已迁移到 registry.py + insight_models/ 插件自动发现
    # 通过 insight_registry.get_name_map() 获取完整映射
}

MODEL_META = {
    # 模型元数据已迁移到 registry.py + insight_models/ 插件自动发现
    # 通过 insight_registry.get_meta_map() 获取完整映射
}

warnings.filterwarnings("ignore", category=UserWarning)

# ── 文件路径 ─────────────────────────────────────────────────────────────────
CONFIG_FILE = Path(__file__).resolve().parents[3] / "database" / "data" / "market_insight_config.json"
MARKET_INSIGHT_DB_FILE = Path(__file__).resolve().parents[3] / "database" / "data" / "market_insight.db"
FORECAST_VERSION_FILE = (
    Path(__file__).resolve().parents[3] / "database" / "data" / "market_insight_forecast_versions.json"
)
DEFAULT_EXCEL_PATH = os.getenv("MARKET_INSIGHT_EXCEL_PATH", "")

DEFAULT_RUNTIME_CONFIG: dict[str, Any] = {
    "min_train_size": 12,  # 后备默认值，运行时由 history_window 动态覆盖
    "backtest_horizon": 18,
    "rolling_mean_window": 6,
    "country_share_window": 12,
    "seasonal_period": 12,
    "seasonal_model": "additive",
    "interval_min_ratio": 0.03,
    "interval_confidence_map": {
        "high": 0.9,
        "medium": 0.8,
        "low": 0.95,
    },
    "scenario_optimistic_pct": 0.05,
    "scenario_pessimistic_pct": -0.05,
    "version_retention_limit": 50,
    "version_list_limit": 10,
    "bias_preview_limit": 6,
    "default_backcast_count": 2,
    "available_horizons": [1, 2, 3, 6, 12, 18, 24],
    "available_history_windows": [12, 18, 24, 36],
    "available_seasonal_periods": [3, 6, 12],
    "feature_lag_options": [1, 2, 3, 6, 12],
    "selected_feature_lags": [1, 2, 3, 6, 12],
    "feature_rolling_windows": [3, 6],
    "feature_calendar_enabled": True,
    "feature_include_arrive": True,
    "feature_include_shipment": True,
    "feature_include_price": True,
    "residual_correction_enabled": True,
    "ensemble_max_models": 4,
    "target_col": "total_import",
    "target_label": "总进口量（当月值）",
    "target_series_label": "总进口量",
    "chart_focus": "total",
    "chart_metric_mode": "level",
    "chart_show_forecast_band": True,
    "chart_show_country_share": False,
}


# ── 数据结构 ─────────────────────────────────────────────────────────────────
@dataclass
class ModelResult:
    model_name: str
    forecast: float
    backtest_mape: float
    backtest_mae: float
    backtest_rmse: float
    predictions: pd.Series
    residuals: pd.Series
    diagnostics: dict[str, float | str]
    backtest_decay_mape: float | None = None
    backtest_segment_mape: dict[str, float | None] | None = None  # {"recent_3": ..., "recent_6": ...}
    backtest_trend_signal: str | None = None  # "improving" / "stable" / "degrading"
    error_message: str | None = None
    status: str = "success"


@dataclass
class SeriesDiagnostics:
    name: str
    sample_size: int
    mean: float
    std: float
    cv: float
    yoy_volatility: float
    level_autocorr_1: float
    diff_autocorr_1: float
    trend_slope: float
    trend_r2: float
    approx_stationary: bool


# ── 通用工具 ─────────────────────────────────────────────────────────────────
def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    if isinstance(value, np.floating | float):
        return None if np.isnan(value) else float(value)
    if isinstance(value, np.integer | int):
        return int(value)
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    return value
