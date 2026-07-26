"""
模型性能日志记录器

每次 Insight 计算完成后，将模型关键指标写入 model_performance_log 表。
用于长期跟踪各模型在不同数据场景下的稳定性，为场景化推荐提供反馈闭环。
"""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ..domain.constants import MARKET_INSIGHT_DB_FILE, ModelResult

logger = logging.getLogger(__name__)

_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS model_performance_log (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    model_key        TEXT    NOT NULL,
    sheet_name       TEXT    NOT NULL DEFAULT '',
    target_col       TEXT    NOT NULL,
    backtest_mape    REAL,
    backtest_rmse    REAL,
    data_points      INTEGER,
    seasonal_strength REAL,
    trend_strength   REAL,
    run_at           TEXT    NOT NULL,
    runtime_config_hash TEXT NOT NULL,
    created_at       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    UNIQUE(model_key, runtime_config_hash)
)
"""

_INSERT_SQL = """
INSERT OR REPLACE INTO model_performance_log
    (model_key, sheet_name, target_col, backtest_mape, backtest_rmse,
     data_points, seasonal_strength, trend_strength, run_at, runtime_config_hash)
VALUES
    (:model_key, :sheet_name, :target_col, :backtest_mape, :backtest_rmse,
     :data_points, :seasonal_strength, :trend_strength, :run_at, :runtime_config_hash)
"""


def _get_conn() -> sqlite3.Connection:
    """获取数据库连接并初始化表结构。

    调用方应使用 with 语句管理连接生命周期，或在使用后手动关闭。
    """
    db_path = Path(MARKET_INSIGHT_DB_FILE)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute(_CREATE_TABLE_SQL)
    # 兼容旧表：确保 UNIQUE 约束存在（SQLite 不支持 ALTER TABLE ADD CONSTRAINT UNIQUE）
    try:
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_mp_log_unique "
            "ON model_performance_log(model_key, runtime_config_hash)"
        )
    except sqlite3.OperationalError:
        pass
    conn.commit()
    return conn


def _config_hash(runtime_config: dict[str, Any]) -> str:
    """生成 runtime_config 的 8 位指纹（排除 target_col/target_label 等非模型参数）。"""
    model_keys = {
        "min_train_size",
        "backtest_horizon",
        # "rolling_mean_window",  # 已随 RollingMean 模型移除
        "seasonal_period",
        "seasonal_model",
        "feature_lag_options",
        "selected_feature_lags",
        "feature_rolling_windows",
        "feature_calendar_enabled",
        "feature_include_arrive",
        "feature_include_shipment",
        "feature_include_price",
        "residual_correction_enabled",
        "ensemble_max_models",
    }
    subset = {k: v for k, v in runtime_config.items() if k in model_keys}
    raw = json.dumps(subset, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode()).hexdigest()[:8]


def log_model_performance(
    *,
    model: ModelResult,
    target_col: str,
    data_points: int,
    seasonal_strength: float | None,
    trend_strength: float | None,
    runtime_config: dict[str, Any],
    sheet_name: str = "",
) -> None:
    """将一次计算的模型性能写入 model_performance_log。

    异常不影响主流程（日志写入失败静默跳过）。
    """
    try:
        with _get_conn() as conn:
            conn.execute(
                _INSERT_SQL,
                {
                    "model_key": model.model_name,
                    "sheet_name": sheet_name,
                    "target_col": target_col,
                    "backtest_mape": None
                    if model.backtest_mape != model.backtest_mape
                    else float(model.backtest_mape),  # NaN → None
                    "backtest_rmse": None if model.backtest_rmse != model.backtest_rmse else float(model.backtest_rmse),
                    "data_points": data_points,
                    "seasonal_strength": seasonal_strength,
                    "trend_strength": trend_strength,
                    "run_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "runtime_config_hash": _config_hash(runtime_config),
                },
            )
            conn.commit()
    except Exception as _exc:
        logger.exception("model_performance_log 写入失败（不影响主流程）")


def log_performance_async(
    total_model: ModelResult,
    target_col: str,
    actual_series: pd.Series,
    series_diags: list[Any],
    runtime_config: dict[str, Any],
) -> None:
    """提取诊断指标，写入 model_performance_log（异常静默）。"""
    try:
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
                    logger.warning("Suppressed error in performance_logger: %s", _exc)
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
        logger.warning("Suppressed error in performance_logger: %s", _exc)
        pass
