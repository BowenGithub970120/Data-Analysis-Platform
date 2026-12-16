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

from backend.src.shared.core.paths import BACKEND_SRC_DIR

# ── 国家配置（唯一真相来源，所有模块从这里引用）──
# 新增国家只需在这里加一行，所有下游模块自动生效。
COUNTRY_CONFIG: dict[str, dict[str, str]] = {
    "brazil": {"label": "巴西", "label_en": "Brazil"},
    "argentina": {"label": "阿根廷", "label_en": "Argentina"},
    "uruguay": {"label": "乌拉圭", "label_en": "Uruguay"},
    "australia": {"label": "澳大利亚", "label_en": "Australia"},
    "new_zealand": {"label": "新西兰", "label_en": "New Zealand"},
    "usa": {"label": "美国", "label_en": "USA"},
    "other_countries": {"label": "其他国家", "label_en": "Other Countries"},
}
# 仅含实体国家（不含 other_countries），用于6国求和等场景
REAL_COUNTRY_KEYS = [k for k in COUNTRY_CONFIG if k != "other_countries"]

# ── 国家展示顺序 ──
COUNTRY_ORDER = list(COUNTRY_CONFIG.keys())

# ── 自下而上分国预测的7国列表 ──
BOTTOM_UP_COUNTRIES = list(COUNTRY_CONFIG.keys())
BOTTOM_UP_COUNTRY_LABELS = {k: v["label"] for k, v in COUNTRY_CONFIG.items()}
COUNTRY_LABELS = {
    **BOTTOM_UP_COUNTRY_LABELS,
    "total_import": "总计",
}
warnings.filterwarnings("ignore", category=UserWarning)

# ── 文件路径 ─────────────────────────────────────────────────────────────────
from backend.src.shared.common.db_path import get_db_path

CONFIG_FILE = BACKEND_SRC_DIR / "database" / "data" / "market_insight_config.json"
MARKET_INSIGHT_DB_FILE = Path(get_db_path("market_insight.db"))
FORECAST_VERSION_FILE = BACKEND_SRC_DIR / "database" / "data" / "market_insight_forecast_versions.json"
DEFAULT_EXCEL_PATH = os.getenv("MARKET_INSIGHT_EXCEL_PATH", "")

# ── DB 路径注入机制 ──────────────────────────────────────────────────────────
# P2 阶段既有 MARKET_INSIGHT_DB_FILE 常量保留以兼容既有消费者；
# application 层启动时可通过 configure_db_file() override，
# domain / infrastructure 层应优先调用 get_db_file() 以消除对静态常量的硬引用。
_db_file: Path = MARKET_INSIGHT_DB_FILE


def configure_db_file(path: str | Path) -> None:
    """application 层启动时可调用此函数注入自定义 DB 路径。"""
    global _db_file
    _db_file = Path(path)


def get_db_file() -> Path:
    """application / infrastructure 层获取当前生效的 DB 路径。"""
    return _db_file


DEFAULT_RUNTIME_CONFIG: dict[str, Any] = {
    "min_train_size": 12,
    # rolling_mean_window 已随 RollingMean 模型移除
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
