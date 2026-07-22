# ruff: noqa: F401

from __future__ import annotations

import logging
import math
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .config import (
    get_market_insight_runtime_config,
    get_market_insight_source_config,
)
from .constants import (
    ModelResult,
    SeriesDiagnostics,
)
from .excel_parser import (
    build_dataset,
    get_unused_excel_columns,
    get_used_excel_columns,
    pick_columns,
    prepare_monthly_dataset,
    rank_unused_columns,
    read_ifind_raw,
    summarize_data_quality,
)
from .stats import calc_series_diagnostics

logger = logging.getLogger(__name__)

from ._orchestrator_utils import allocate_country_forecast
from ._result_assembler import assemble_result
from .registry import get_insight_name_map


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
    country_models: dict[str, Any] | None = None,
    model_params: dict[str, Any] | None = None,
    progress_callback: Callable[[int, int, str], None] | None = None,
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

    # ════════════════════════════════════════════════════════════════════
    # Bottom-Up 预测（唯一预测路径）
    # 移除 Top-Down 路径，直接运行 Bottom-Up 分国预测并加总。
    # ════════════════════════════════════════════════════════════════════
    from .constants import TopDownBenchmarkResult
    from .country_forecast import BOTTOM_UP_COUNTRIES, run_bottom_up_forecast, run_top_down_benchmark

    # 如果 country_models 未提供，自动生成 9 国 auto 配置
    if country_models is None:
        country_models = {k: {"model_mode": "auto"} for k in BOTTOM_UP_COUNTRIES}

    # 直接使用传入的 horizon，不做强制覆盖（之前 max(horizon,12) 导致前后端行为不一致）
    bu_runtime_config = {**runtime_config, "target_col": target_col, "history_window": history_window}

    # ── 并行执行：Bottom-Up（主路径）+ Top-Down（基准参照）──
    with ThreadPoolExecutor(max_workers=3) as executor:
        bu_future = executor.submit(
            run_bottom_up_forecast,
            monthly_df=monthly_df,
            country_models=country_models,
            runtime_config=bu_runtime_config,
            history_window=history_window,
            horizon=horizon,
            progress_callback=progress_callback,
        )
        td_future = executor.submit(
            run_top_down_benchmark,
            monthly_df=monthly_df,
            runtime_config=bu_runtime_config,
            history_window=history_window,
            horizon=horizon,
        )

        # 等待 Bottom-Up 完成（主路径，必须成功）
        bu_result = bu_future.result()

        # 等待 Top-Down 完成（基准参照，可失败）
        try:
            td_result = td_future.result()
        except Exception as exc:
            logger.warning("Top-Down benchmark failed: %s", exc)
            td_result = TopDownBenchmarkResult(status="failed", error_message=str(exc))

    # 从 Bottom-Up 结果填充核心字段
    total_forecast_value = float(bu_result.total_forecast)
    forecast_values = list(bu_result.total_forecast_values)
    country_forecast_dict: dict[str, float] = {}
    for _ck, _cr in bu_result.country_results.items():
        country_forecast_dict[_ck] = float(_cr.forecast_value)

    # 聚合分国指标
    _valid_mapes = [
        r.backtest_mape
        for r in bu_result.country_results.values()
        if r.backtest_mape is not None and not (isinstance(r.backtest_mape, float) and math.isnan(r.backtest_mape))
    ]
    _valid_maes = [
        r.backtest_mae
        for r in bu_result.country_results.values()
        if r.backtest_mae is not None and not (isinstance(r.backtest_mae, float) and math.isnan(r.backtest_mae))
    ]
    _valid_rmses = [
        r.backtest_rmse
        for r in bu_result.country_results.values()
        if r.backtest_rmse is not None and not (isinstance(r.backtest_rmse, float) and math.isnan(r.backtest_rmse))
    ]
    _agg_mape = float(np.mean(_valid_mapes)) if _valid_mapes else None
    _agg_mae = float(np.mean(_valid_maes)) if _valid_maes else None
    _agg_rmse = float(np.sqrt(np.sum([r**2 for r in _valid_rmses]))) if _valid_rmses else None

    # ── P0: 独立测试集指标聚合 ──
    _valid_test_mapes = [
        r.test_mape
        for r in bu_result.country_results.values()
        if r.test_mape is not None and not (isinstance(r.test_mape, float) and math.isnan(r.test_mape))
    ]
    _valid_test_maes = [
        r.test_mae
        for r in bu_result.country_results.values()
        if r.test_mae is not None and not (isinstance(r.test_mae, float) and math.isnan(r.test_mae))
    ]
    _valid_test_rmses = [
        r.test_rmse
        for r in bu_result.country_results.values()
        if r.test_rmse is not None and not (isinstance(r.test_rmse, float) and math.isnan(r.test_rmse))
    ]
    _agg_test_mape = float(np.mean(_valid_test_mapes)) if _valid_test_mapes else None
    _agg_test_mae = float(np.mean(_valid_test_maes)) if _valid_test_maes else None
    _agg_test_rmse = float(np.sqrt(np.sum([r**2 for r in _valid_test_rmses]))) if _valid_test_rmses else None

    # ── 训练集指标聚合（独立于 backtest_mape）──
    _valid_train_mapes = [
        r.train_mape
        for r in bu_result.country_results.values()
        if r.train_mape is not None and not (isinstance(r.train_mape, float) and math.isnan(r.train_mape))
    ]
    _valid_train_maes = [
        r.train_mae
        for r in bu_result.country_results.values()
        if r.train_mae is not None and not (isinstance(r.train_mae, float) and math.isnan(r.train_mae))
    ]
    _valid_train_rmses = [
        r.train_rmse
        for r in bu_result.country_results.values()
        if r.train_rmse is not None and not (isinstance(r.train_rmse, float) and math.isnan(r.train_rmse))
    ]
    _agg_train_mape = float(np.mean(_valid_train_mapes)) if _valid_train_mapes else None
    _agg_train_mae = float(np.mean(_valid_train_maes)) if _valid_train_maes else None
    _agg_train_rmse = float(np.sqrt(np.sum([r**2 for r in _valid_train_rmses]))) if _valid_train_rmses else None

    # ── 委托结果组装给 _result_assembler ────────────────────────────────
    return assemble_result(
        monthly_df=monthly_df,
        train_df=train_df,
        bu_result=bu_result,
        td_result=td_result,
        runtime_config=runtime_config,
        source_config=source_config,
        quality=quality,
        used_columns=used_columns,
        unused_columns=unused_columns,
        ranked_unused=ranked_unused,
        history_window=history_window,
        horizon=horizon,
        model_mode=model_mode,
        target_month=target_month,
        seasonal_period=seasonal_period,
        seasonal_model=seasonal_model,
        series_diags=series_diags,
        target_col=target_col,
        target_label=target_label,
        target_series_label=target_series_label,
        total_forecast_value=total_forecast_value,
        forecast_values=forecast_values,
        country_forecast_dict=country_forecast_dict,
        _agg_mape=_agg_mape,
        _agg_mae=_agg_mae,
        _agg_rmse=_agg_rmse,
        _agg_test_mape=_agg_test_mape,
        _agg_test_mae=_agg_test_mae,
        _agg_test_rmse=_agg_test_rmse,
        _agg_train_mape=_agg_train_mape,
        _agg_train_mae=_agg_train_mae,
        _agg_train_rmse=_agg_train_rmse,
        fallback_backcast_targets=fallback_backcast_targets,
    )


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
    country_models: dict[str, Any] | None = None,
    progress_callback: Callable[[int, int, str], None] | None = None,
) -> dict[str, Any]:
    from ._insight_pipeline import _calculate_market_insight_from_sqlite
    from .history_table_pivot import _get_available_history_sheets
    from .history_table_sync import _get_market_insight_db_path

    # Bottom-Up: country_models 为 None 时自动生成 9 国 auto 配置
    if country_models is None:
        from .country_forecast import BOTTOM_UP_COUNTRIES

        country_models = {k: {"model_mode": "auto"} for k in BOTTOM_UP_COUNTRIES}

    config = get_market_insight_source_config()
    data_source_mode = config.get("data_source_mode", "preset")
    selected_feature_columns = config.get("selected_feature_columns") or []
    get_market_insight_runtime_config()
    if horizon < 1 or horizon > 12:
        raise ValueError("预测期数仅支持 1-12 期")
    if history_window < 6 or history_window > 60:
        raise ValueError("历史窗口仅支持 6-60 期")
    # model_mode 不再用于 Top-Down 选模型，仅保留参数供分国模型参考
    if model_mode not in {"auto", "recommended", *get_insight_name_map()}:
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
                country_models=country_models,
                model_params=model_params,
                progress_callback=progress_callback,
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
        enabled_models=enabled_models,
        country_models=country_models,
        model_params=model_params,
        progress_callback=progress_callback,
    )

