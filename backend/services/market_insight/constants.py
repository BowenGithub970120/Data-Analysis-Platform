"""
常量、数据结构与通用工具函数
"""

from __future__ import annotations

import os
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

# ── 国家展示顺序 ──
COUNTRY_ORDER = [
    "brazil",
    "argentina",
    "uruguay",
    "new_zealand",
    "australia",
    "usa",
    "chile",
    "bolivia",
    "other_countries",
]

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
    "chile": "智利",
    "bolivia": "玻利维亚",
    "other_countries": "其他国家",
    "total_import": "总计",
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
    "min_train_size": 12,
    "rolling_mean_window": 6,
    "seasonal_period": 12,
    "residual_correction_enabled": True,
    "ensemble_max_models": 4,
    # ── 以下仅用于 UI 展示 / 下拉选项，不影响预测值 ──
    "version_retention_limit": 50,
    "version_list_limit": 10,
    "bias_preview_limit": 6,
    "default_backcast_count": 2,
    "available_horizons": [1, 2, 3, 6, 12, 18, 24],
    "available_history_windows": [12, 18, 24, 36],
    "available_seasonal_periods": [3, 6, 12],
    "chart_focus": "total",
    "chart_metric_mode": "level",
    "chart_show_fitted_lines": True,
    "chart_show_country_share": True,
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
    degraded: bool = False  # auto 选出后 MAPE > 25% 标记为退化
    close_runner_up: str | None = None  # CV MAPE 次优模型 label（gap < 2% 时记录）
    cv_mape_gap: float | None = None  # 最优与次优的 CV MAPE 差值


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
@dataclass
class TopDownBenchmarkResult:
    """总量独立建模基准参照结果"""

    target_col: str = "total_import"
    model: Any = None
    total_forecast: float | None = None
    forecast_timeline: list = field(default_factory=list)
    status: str = "pending"  # "success" | "failed"
    error_message: str | None = None
    model_detail: dict | None = None
    backtest_mape: float | None = None
    backtest_mae: float | None = None
    backtest_rmse: float | None = None
    all_models: list = field(default_factory=list)
    model_selection_log: list = field(default_factory=list)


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
