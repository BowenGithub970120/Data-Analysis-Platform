"""
Insight 预测管道：从 SQLite 数据到预测结果
=========================================
提取 _calculate_market_insight_from_sqlite 以打破 history_table ↔ orchestrator 循环依赖。

该函数被 orchestrator.py（预置模式分支）和 history_table.py（旧兼容路径）共同使用。
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd

from ..domain.config import get_market_insight_runtime_config, get_market_insight_source_config
from ..domain.constants import DEFAULT_RUNTIME_CONFIG
from ..infrastructure.data_sources.excel_parser import summarize_data_quality
from ..infrastructure.data_sources.history_table_sync import _get_market_insight_db_path
from ..infrastructure.repositories.market_insight_repository import MarketInsightRepository

logger = logging.getLogger(__name__)


def _calculate_market_insight_from_sqlite(
    horizon: int,
    model_mode: str,
    history_window: int,
    target_month: str | None,
    backcast_targets: list[str] | None,
    seasonal_period: int,
    seasonal_model: str,
    selected_feature_columns: list[str] | None = None,
    enabled_models: list[str] | None = None,
    country_models: dict[str, Any] | None = None,
    model_params: dict[str, Any] | None = None,
    progress_callback: Callable[[int, int, str], None] | None = None,
) -> dict[str, Any]:
    db_path = _get_market_insight_db_path()
    if not db_path.exists():
        raise ValueError("SQLite 数据库不存在")

    repo = MarketInsightRepository(db_path)
    count = repo.count_market_import_rows(timeout=30)
    if count == 0:
        raise ValueError("SQLite 数据不足，无法生成行情洞察结果")
    target_col = get_market_insight_runtime_config().get("target_col", "total_import")
    from ..infrastructure.data_sources.training_feature_plan import build_preset_training_dataset

    monthly_df, resolved_feature_columns, training_plan = build_preset_training_dataset(
        selected_feature_columns=selected_feature_columns,
        target_col=target_col,
    )
    monthly_df = monthly_df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)

    runtime_config = get_market_insight_runtime_config()
    runtime_config["selected_feature_columns"] = list(resolved_feature_columns)
    available_target_months = monthly_df["date"].dropna().dt.strftime("%Y-%m").tolist()
    next_target_month = (
        (monthly_df["date"].dropna().max() + pd.offsets.MonthEnd(1)).strftime("%Y-%m")
        if not monthly_df["date"].dropna().empty
        else None
    )
    max_horizon = max(runtime_config.get("available_horizons", DEFAULT_RUNTIME_CONFIG["available_horizons"]))

    def _is_valid_target_month(month_text: str) -> bool:
        if month_text in available_target_months:
            return True
        if next_target_month and month_text == next_target_month:
            return True
        latest_period = (
            monthly_df["date"].dropna().max().to_period("M") if not monthly_df["date"].dropna().empty else None
        )
        target_period = pd.Period(month_text, freq="M") if month_text else None
        if latest_period is None or target_period is None:
            return False
        return latest_period - 12 <= target_period <= latest_period + max_horizon

    if target_month and not _is_valid_target_month(target_month):
        raise ValueError(f"目标月份不在可选范围内：{target_month}")
    from ..domain.constants import REAL_COUNTRY_KEYS

    monthly_df["year_month"] = monthly_df["date"].dt.to_period("M")
    country_cols = [col for col in REAL_COUNTRY_KEYS if col in monthly_df.columns]
    monthly_df["country_sum"] = (
        monthly_df[country_cols].sum(axis=1, min_count=1) if country_cols else pd.Series(np.nan, index=monthly_df.index)
    )
    # 始终重新计算 other_countries = total_import - 6国之和，作为兜底保证
    monthly_df["other_countries"] = monthly_df["total_import"] - monthly_df["country_sum"]
    neg_mask = monthly_df["other_countries"] < 0
    if neg_mask.any():
        neg_count = int(neg_mask.sum())
        neg_max = float(monthly_df.loc[neg_mask, "other_countries"].min())
        neg_months = monthly_df.loc[neg_mask, "date"].dt.strftime("%Y-%m").tolist()
        logger.warning(
            "other_countries 出现负值 (%d 个月, 最小值 %.0f): %s — "
            "total_import 与 country_sum(6国汇易网) 口径不一致，已 clamp 0",
            neg_count,
            neg_max,
            neg_months[:5],
        )
    monthly_df.loc[neg_mask, "other_countries"] = 0
    monthly_df["shipment_gap"] = np.nan
    monthly_df["arrive_gap"] = np.nan
    monthly_df["month_num"] = monthly_df["date"].dt.month
    used_columns = [target_col] + [
        c
        for c in monthly_df.columns
        if c not in ("date", "year_month", "country_sum", "other_countries", "shipment_gap", "arrive_gap", "month_num")
    ]
    unused_columns: list[str] = []
    ranked_unused = pd.DataFrame(columns=["field_name", "relevance_score", "data_quality"])
    quality = summarize_data_quality(monthly_df.assign(is_month_end=True), monthly_df)
    source_config = get_market_insight_source_config()
    source_config["training_feature_plan"] = training_plan
    runtime_config["seasonal_period"] = seasonal_period
    runtime_config["seasonal_model"] = seasonal_model

    from .orchestrator import _build_market_insight_result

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
        enabled_models=enabled_models,
        country_models=country_models,
        model_params=model_params,
        progress_callback=progress_callback,
    )
