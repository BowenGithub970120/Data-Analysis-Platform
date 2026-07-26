"""
Orchestrator 结果组装器

从 orchestrator.py 的 _build_market_insight_result 提取的结果组装逻辑。
负责将 Bottom-Up/Top-Down 结果 + 原始数据组装为前端所需的完整 result dict。

文件名以 _ 开头表示包内私有，不应对包外暴露。
"""

from __future__ import annotations

import logging
import math
from dataclasses import asdict
from typing import Any

import numpy as np
import pandas as pd

from ..domain.constants import (
    BOTTOM_UP_COUNTRY_LABELS,
    COUNTRY_CONFIG,
    COUNTRY_LABELS,
    DEFAULT_RUNTIME_CONFIG,
    ModelResult,
    SeriesDiagnostics,
    TopDownBenchmarkResult,
    _json_safe,
)
from ..domain.models import get_last_failed_models
from ..infrastructure.builders.chart_builder import (
    build_country_line_rows,
    build_default_backcast_targets,
    build_total_line_rows,
    seasonal_decompose_series,
)
from ..infrastructure.builders.diagnostic_builder import build_model_diagnostics
from ..infrastructure.builders.table_builder import (
    _build_safe_dynamic_mapping,
    build_dynamic_field_payload,
    build_forecast_breakdown_rows,
    build_history_table,
)
from ..infrastructure.performance_logger import log_performance_async
from .reconciliation import run_all_reconciliations

logger = logging.getLogger(__name__)


def _build_model_meta(
    bu_result: Any,
    target_month: str | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """构建 model_rows, model_recommendations, backcast_rows, bias_review_preview, model_diagnostics。"""
    model_rows = [
        _json_safe(
            {
                "model_name": r.model_name,
                "backtest_mape": r.backtest_mape,
                "backtest_mae": r.backtest_mae,
                "backtest_rmse": r.backtest_rmse,
                "backtest_mbe": None,
                "backtest_peak_deviation": None,
                "train_mape": r.train_mape,
                "train_mae": r.train_mae,
                "train_rmse": r.train_rmse,
                "test_mape": r.test_mape,
                "test_mae": r.test_mae,
                "test_rmse": r.test_rmse,
                "test_size": r.test_size,
                "error_message": r.error_message,
                "status": r.status,
            }
        )
        for r in bu_result.country_results.values()
    ]

    model_recommendations: list[dict[str, Any]] = []
    backcast_rows: list[dict[str, Any]] = []
    bias_review_preview: list[dict[str, Any]] = []
    model_diagnostics: dict[str, Any] = {}
    for _ck, _cr in bu_result.country_results.items():
        if _cr.status == "success":
            model_recommendations.append(
                {
                    "country": _cr.country_label,
                    "country_key": _cr.country_key,
                    "model_name": _cr.model_name,
                    "model_key": _cr.model_key,
                    "backtest_mape": _cr.backtest_mape,
                    "backtest_mae": _cr.backtest_mae,
                    "backtest_rmse": _cr.backtest_rmse,
                    "train_mape": _cr.train_mape,
                    "train_mae": _cr.train_mae,
                    "train_rmse": _cr.train_rmse,
                    "test_mape": _cr.test_mape,
                    "test_mae": _cr.test_mae,
                    "test_rmse": _cr.test_rmse,
                    "test_size": _cr.test_size,
                    "status": _cr.status,
                }
            )
        backcast_rows.append(
            {
                "target_month": target_month or "最新",
                "country": _cr.country_label,
                "model_name": _cr.model_name,
                "forecast_value": _cr.forecast_value,
                "backtest_mape": _cr.backtest_mape,
                "backtest_mae": _cr.backtest_mae,
                "backtest_rmse": _cr.backtest_rmse,
                "status": _cr.status,
                "error_message": _cr.error_message,
            }
        )
        bias_review_preview.append(
            {
                "country": _cr.country_label,
                "model": _cr.model_name,
                "error_pct": _cr.backtest_mape,
                "error_abs": _cr.backtest_mae,
                "direction": "over" if (_cr.backtest_mape or 0) > 0 else "under",
                "status": _cr.status,
            }
        )
        _detail = bu_result.country_model_detail_map.get(_ck, {})
        model_diagnostics[_cr.country_label] = {
            "model_name": _cr.model_name,
            "backtest_mape": _cr.backtest_mape,
            "backtest_mae": _cr.backtest_mae,
            "backtest_rmse": _cr.backtest_rmse,
            "status": _cr.status,
            "error_message": _cr.error_message,
            "optimized_params": _cr.optimized_params,
            "model_detail": _detail,
        }

    return model_rows, model_recommendations, backcast_rows, bias_review_preview, model_diagnostics


def _build_country_diagnostics(
    bu_result: Any,
    monthly_df: pd.DataFrame,
) -> tuple[dict[str, Any], dict[str, list[dict[str, Any]]]]:
    """构建分国深度诊断数据和所有模型评估结果。"""
    country_diagnostics_map: dict[str, Any] = {}
    country_all_models_map: dict[str, list[dict[str, Any]]] = {}
    for _ck, _cr in bu_result.country_results.items():
        if hasattr(_cr, "all_models_results") and _cr.all_models_results:
            country_all_models_map[_ck] = _cr.all_models_results
        elif _cr.status == "success":
            country_all_models_map[_ck] = [
                {
                    "model_name": _cr.model_name,
                    "model_key": _cr.model_key,
                    "backtest_mape": _cr.backtest_mape,
                    "backtest_mae": _cr.backtest_mae,
                    "backtest_rmse": _cr.backtest_rmse,
                    "status": _cr.status,
                    "is_optimal": True,
                }
            ]
        if _cr.status == "success" and _cr.residuals and _cr.predictions and len(_cr.residuals) >= 4:
            try:
                _actual = monthly_df.set_index("date")[_cr.col_key].dropna().astype(float)
                _synthetic_model = ModelResult(
                    model_name=_cr.model_name,
                    forecast=_cr.forecast_value,
                    backtest_mape=_cr.backtest_mape or 0.0,
                    backtest_mae=_cr.backtest_mae or 0.0,
                    backtest_rmse=_cr.backtest_rmse or 0.0,
                    predictions=pd.Series(_cr.predictions),
                    residuals=pd.Series(_cr.residuals),
                    diagnostics={},
                )
                country_diagnostics_map[_ck] = build_model_diagnostics(
                    total_model=_synthetic_model,
                    actual_series=_actual,
                )
            except Exception as e:
                logger.error("Unexpected error in result assembler: %s", e)
                logger.warning("国家 %s 深度诊断构建失败", _cr.country_label)
    return country_diagnostics_map, country_all_models_map


def _build_forecast_interval(
    bu_result: Any,
    monthly_df: pd.DataFrame,
    total_forecast_value: float,
    forecast_values: list[float],
    target_month: str | None,
    history_window: int,
    horizon: int,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], str, str, str, str, str, str]:
    """构建时间轴、Bootstrap 置信区间、forecast_scenarios、forecast_version、summary_text。"""
    latest_date = monthly_df["date"].dropna().max()
    latest_actual_month = latest_date.strftime("%Y-%m")
    default_target_month = (latest_date + pd.offsets.MonthEnd(1)).strftime("%Y-%m")
    effective_target_month = target_month or default_target_month
    latest_period = latest_date.to_period("M")
    pd.Period(effective_target_month, freq="M")
    forecast_start_period = latest_period + 1
    forecast_start_month = forecast_start_period.strftime("%Y-%m")

    confidence_level = 0.8
    _bootstrap_done = False
    forecast_interval = {
        "point_forecast": total_forecast_value,
        "lower_bound": total_forecast_value,
        "upper_bound": total_forecast_value,
        "confidence_level": confidence_level,
    }
    try:
        from backend.src.apps.market_insight.infrastructure.analysis_engine.diagnostics import (
            bootstrap_residuals as _bs_residuals,
        )

        _residuals_list: list[float] = []
        for _cr in bu_result.country_results.values():
            if _cr.status == "success" and _cr.residuals is not None:
                _residuals_list.extend(_cr.residuals)
        if len(_residuals_list) >= 2 and len(forecast_values) >= 2:
            _res_pd = pd.Series(_residuals_list)
            _pred_pd = pd.Series(forecast_values[: len(forecast_values)])
            _bs = _bs_residuals(residuals=_res_pd, predictions=_pred_pd, n_iterations=200)
            _bs_lower = _bs.get("lower_band", []) or []
            _bs_upper = _bs.get("upper_band", []) or []
            if _bs_lower and _bs_upper:
                forecast_interval = {
                    "point_forecast": total_forecast_value,
                    "lower_bound": float(sum(_bs_lower)) / len(_bs_lower),
                    "upper_bound": float(sum(_bs_upper)) / len(_bs_upper),
                    "confidence_level": float(_bs.get("confidence_level", 0.95)),
                    "interval_width": float(sum(_bs_upper)) / len(_bs_upper) - float(sum(_bs_lower)) / len(_bs_lower),
                    "uncertainty_level": "bootstrap",
                    "explanation": f"自下而上 Bootstrap 置信区间（{_bs.get('n_iterations', 200)} 次重采样）",
                    "bootstrap_n_iterations": int(_bs.get("n_iterations", 200)),
                }
                _bootstrap_done = True
    except Exception as e:
        logger.error("Unexpected error in result assembler: %s", e)
        logger.warning("Bootstrap CI 计算失败，回退至简单±10%")

    if not _bootstrap_done:
        _interval_width = total_forecast_value * 0.1
        forecast_interval = {
            "point_forecast": total_forecast_value,
            "lower_bound": total_forecast_value - _interval_width,
            "upper_bound": total_forecast_value + _interval_width,
            "confidence_level": 0.8,
            "interval_width": _interval_width,
            "uncertainty_level": "simple_10pct",
            "explanation": "自下而上预测，简单±10%区间（Bootstrap 不可用时的回退）",
        }

    forecast_scenarios = {
        "optimistic": forecast_interval["upper_bound"],
        "pessimistic": forecast_interval["lower_bound"],
        "base": total_forecast_value,
    }
    forecast_version = {
        "version_id": f"bu_{effective_target_month}",
        "version_label": f"自下而上预测 {effective_target_month}",
        "target_month": effective_target_month,
        "latest_actual_month": latest_actual_month,
        "model_mode": "bottom_up",
        "history_window": history_window,
        "horizon": horizon,
        "total_forecast": total_forecast_value,
        "forecast_interval": forecast_interval,
        "forecast_scenarios": forecast_scenarios,
    }
    summary_text = (
        f"自下而上加总预测：9国独立预测加总，总预测值 {total_forecast_value:.0f}，目标月份 {effective_target_month}。"
    )

    return (
        forecast_interval,
        forecast_scenarios,
        forecast_version,
        summary_text,
        latest_actual_month,
        default_target_month,
        effective_target_month,
        forecast_start_month,
        latest_date.strftime("%Y-%m"),
    )


def _build_data_presentation(
    monthly_df: pd.DataFrame,
    target_col: str,
    target_label: str,
    target_series_label: str,
    history_window: int,
    total_forecast_value: float,
    country_forecast_dict: dict[str, float],
    forecast_values: list[float],
    forecast_start_month: str,
    effective_target_month: str,
    bu_result: Any,
    runtime_config: dict[str, Any],
    seasonal_period: int,
    fallback_backcast_targets: list[str] | None,
    default_target_month: str,
) -> tuple[
    dict[str, str],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    dict[str, Any],
    dict[str, Any],
    dict[str, Any],
    list[str],
    list[str],
    list[str],
]:
    """构建数据展示：safe_mapping/history/dynamic_fields/forecast_timeline/decomposition。"""
    _country_labels = {k: f"{v['label']}进口数量" for k, v in COUNTRY_CONFIG.items()}
    safe_mapping = _build_safe_dynamic_mapping(
        monthly_df,
        {
            target_col: target_series_label,
            "arrive_actual": "到港当期值合计",
            **_country_labels,
        },
    )
    history_rows = build_history_table(monthly_df, history_window, target_col)
    dynamic_field_groups, dynamic_field_rows = build_dynamic_field_payload(monthly_df, safe_mapping, history_window)
    forecast_breakdown_rows = build_forecast_breakdown_rows(
        monthly_df,
        forecast_start_month,
        total_forecast_value,
        pd.Series(country_forecast_dict),
        target_col=target_col,
        target_label=target_label,
    )
    forecast_timeline_rows: list[dict[str, Any]] = []
    for i, val in enumerate(forecast_values):
        month_date = pd.Period(forecast_start_month, freq="M") + i
        month_str = month_date.strftime("%Y-%m")
        forecast_timeline_rows.append(
            {
                "month": month_str,
                "country": "total_import",
                "country_label": COUNTRY_LABELS.get("total_import", "总计"),
                "forecast_value": float(val),
            }
        )
        for _ck, _cr in bu_result.country_results.items():
            cv = float(_cr.forecast_values_timeline[i]) if i < len(_cr.forecast_values_timeline) else 0.0
            forecast_timeline_rows.append(
                {
                    "month": month_str,
                    "country": _ck,
                    "country_label": BOTTOM_UP_COUNTRY_LABELS.get(_ck, _ck),
                    "forecast_value": cv,
                }
            )
    selected_model_interpretation = {
        "model_name": "自下而上加总",
        "target_month": effective_target_month,
        "confidence_level": 0.8,
        "explanation": "9国独立预测加总",
    }

    decomposition = seasonal_decompose_series(monthly_df.set_index("date")[target_col], runtime_config)
    _known_non_country = {
        "date",
        "year_month",
        "month_num",
        target_col,
        "arrive_actual",
        "arrive_forecast_current",
        "arrive_forecast_next",
        "arrive_forecast_phase_next",
        "shipment_actual_total",
        "shipment_forecast_current_total",
        "shipment_forecast_next_total",
        "country_sum",
        "other_countries",
        "shipment_gap",
        "arrive_gap",
    }
    _country_keys = [
        c
        for c in monthly_df.columns
        if c not in _known_non_country and monthly_df[c].dtype in (np.float64, np.int64, float, int)
    ]
    _source_labels = {target_col: target_label, **COUNTRY_LABELS}
    _missing_labels = [k for k in _country_keys if k not in _source_labels]
    if _missing_labels:
        try:
            import sqlite3

            from ..infrastructure.data_sources.history_table import _get_market_insight_db_path

            db_path = _get_market_insight_db_path()
            if db_path.exists():
                with sqlite3.connect(str(db_path), timeout=10) as _conn:
                    _all_rows = _conn.execute(
                        """SELECT DISTINCT region_name FROM market_import_monthly
                        WHERE region_name IS NOT NULL AND region_name != '合计'
                        ORDER BY region_name"""
                    ).fetchall()
                    _reverse = {v: k for k, v in COUNTRY_LABELS.items() if k != "total_import"}
                    _region_map: dict[str, str] = {}
                    for (_rn,) in _all_rows:
                        _mapped_key = _reverse.get(_rn, _rn.lower().replace(" ", "_"))
                        _region_map[_mapped_key] = _rn
                    for _key in _missing_labels:
                        if _key in _region_map:
                            _source_labels[_key] = _region_map[_key]
                    for _key in _missing_labels:
                        if _key not in _source_labels:
                            _source_labels[_key] = _key
        except Exception as e:
            logger.error("Unexpected error in result assembler: %s", e)
            logger.warning("Suppressed error in result_builder")
            for _key in _missing_labels:
                _source_labels[_key] = _key
    seasonal_decomposition_map: dict[str, Any] = {
        target_col: {"source_name": target_col, "source_label": target_label, **decomposition}
    }
    for key in _country_keys:
        if key in monthly_df.columns and monthly_df[key].notna().sum() >= seasonal_period * 2:
            decomp = seasonal_decompose_series(monthly_df.set_index("date")[key], runtime_config)
            seasonal_decomposition_map[key] = {
                "source_name": key,
                "source_label": _source_labels.get(key, key),
                **decomp,
            }

    default_backcast_targets = fallback_backcast_targets or build_default_backcast_targets(monthly_df, runtime_config)
    available_actual_months = sorted(set(monthly_df["date"].dropna().dt.strftime("%Y-%m")))
    available_target_months = sorted(set(available_actual_months + [default_target_month]))

    return (
        safe_mapping,
        history_rows,
        dynamic_field_groups,
        dynamic_field_rows,
        forecast_breakdown_rows,
        forecast_timeline_rows,
        selected_model_interpretation,
        decomposition,
        seasonal_decomposition_map,
        default_backcast_targets,
        available_actual_months,
        available_target_months,
    )


def _build_reconciliation(
    bu_result: Any,
    td_result: TopDownBenchmarkResult,
    monthly_df: pd.DataFrame,
) -> dict[str, Any] | None:
    """运行层次调和并返回结果 dict 或 None。"""
    try:
        country_forecasts_map: dict[str, float] = {}
        if bu_result and bu_result.country_results:
            for ck, cr in bu_result.country_results.items():
                country_forecasts_map[ck] = float(cr.forecast_value)

        bu_total = bu_result.total_forecast if bu_result else None
        td_total = (
            td_result.total_forecast
            if td_result and td_result.status == "success" and td_result.total_forecast is not None
            else None
        )

        if bu_total is None or bu_total <= 0 or not country_forecasts_map:
            logger.warning("层次调和跳过：BU总量或各国预测数据不足")
            return None

        historical_errors: dict[str, list[float]] = {}
        if bu_result and bu_result.country_results:
            for ck, cr in bu_result.country_results.items():
                if cr.residuals and len(cr.residuals) >= 2:
                    historical_errors[ck] = list(cr.residuals)

        country_history: dict[str, list[float]] = {}
        history_months: list[str] = []
        if bu_result and bu_result.country_results:
            for ck, cr in bu_result.country_results.items():
                if cr.predictions and len(cr.predictions) >= 2:
                    country_history[ck] = list(cr.predictions)
                    if not history_months:
                        n_hist = len(cr.predictions)
                        tail_dates = monthly_df.tail(n_hist)["date"]
                        history_months = [d.strftime("%Y-%m") for d in tail_dates]

        td_history: list[float] | None = None
        if td_result and td_result.status == "success" and td_result.model is not None:
            try:
                td_model = td_result.model
                if hasattr(td_model, "predictions") and td_model.predictions is not None:
                    td_preds = td_model.predictions
                    if len(td_preds) > 0:
                        if country_history:
                            n_hist = len(next(iter(country_history.values())))
                            td_history = [float(v) for v in td_preds.values[-n_hist:]]
            except Exception as e:
                logger.error("Unexpected error in result assembler: %s", e)
                pass

        reconciliation_results = run_all_reconciliations(
            country_forecasts=country_forecasts_map,
            bu_total=bu_total,
            td_total=td_total,
            historical_errors=historical_errors,
            country_history=country_history if country_history else None,
            td_history=td_history,
            history_months=history_months if history_months else None,
        )
        return {
            algo: _json_safe(asdict(r)) for algo, r in reconciliation_results.items()
        }
    except Exception as e:
        logger.warning("层次调和失败（不影响主流程）: %s", e)
        return None


def assemble_result(
    monthly_df: pd.DataFrame,
    train_df: pd.DataFrame,
    bu_result: Any,
    td_result: TopDownBenchmarkResult,
    runtime_config: dict[str, Any],
    source_config: dict[str, Any],
    quality: dict[str, Any],
    used_columns: list[str],
    unused_columns: list[str],
    ranked_unused: pd.DataFrame,
    history_window: int,
    horizon: int,
    model_mode: str,
    target_month: str | None,
    seasonal_period: int,
    seasonal_model: str,
    series_diags: list[SeriesDiagnostics],
    target_col: str,
    target_label: str,
    target_series_label: str,
    total_forecast_value: float,
    forecast_values: list[float],
    country_forecast_dict: dict[str, float],
    _agg_mape: float | None,
    _agg_mae: float | None,
    _agg_rmse: float | None,
    _agg_test_mape: float | None,
    _agg_test_mae: float | None,
    _agg_test_rmse: float | None,
    _agg_train_mape: float | None,
    _agg_train_mae: float | None,
    _agg_train_rmse: float | None,
    fallback_backcast_targets: list[str] | None = None,
) -> dict[str, Any]:
    """将 Bottom-Up 结果 + 原始数据组装为前端所需的完整 result dict。"""

    model_detail_map = bu_result.country_model_detail_map

    (
        model_rows,
        model_recommendations,
        backcast_rows,
        bias_review_preview,
        model_diagnostics,
    ) = _build_model_meta(bu_result, target_month)

    last_actual = float(monthly_df[target_col].dropna().iloc[-1]) if monthly_df[target_col].notna().any() else 0.0
    forecast_change = total_forecast_value - last_actual

    # ── 分国深度诊断：为每国构建诊断图表数据（直方图/ACF/PACF/相空间）──
    country_diagnostics_map, country_all_models_map = _build_country_diagnostics(bu_result, monthly_df)

    # ── Fix #9: 时间轴与置信区间（Bootstrap 替代简单±10%）──────────────────
    (
        forecast_interval,
        forecast_scenarios,
        forecast_version,
        summary_text,
        latest_actual_month,
        default_target_month,
        effective_target_month,
        forecast_start_month,
        _latest_actual_month_dup,
    ) = _build_forecast_interval(
        bu_result,
        monthly_df,
        total_forecast_value,
        forecast_values,
        target_month,
        history_window,
        horizon,
    )
    saved_version_list: list[dict[str, Any]] = []

    # ── 数据展示（保持不变）──────────────────────────────────────────
    (
        safe_mapping,
        history_rows,
        dynamic_field_groups,
        dynamic_field_rows,
        forecast_breakdown_rows,
        forecast_timeline_rows,
        selected_model_interpretation,
        decomposition,
        seasonal_decomposition_map,
        default_backcast_targets,
        available_actual_months,
        available_target_months,
    ) = _build_data_presentation(
        monthly_df,
        target_col,
        target_label,
        target_series_label,
        history_window,
        total_forecast_value,
        country_forecast_dict,
        forecast_values,
        forecast_start_month,
        effective_target_month,
        bu_result,
        runtime_config,
        seasonal_period,
        fallback_backcast_targets,
        default_target_month,
    )

    # ── 构建 Bottom-Up 回测拟合值（9国 fitted values 按月份加总）──
    _backtest_predictions: pd.Series | None = None
    if bu_result and bu_result.country_results:
        _summed: dict[pd.Timestamp, float] = {}
        for _cr in bu_result.country_results.values():
            if _cr.status != "success" or not _cr.predictions:
                continue
            _col = _cr.col_key
            if _col not in train_df.columns:
                continue
            # 该国在 train_df 中的非空日期（predictions 与这些日期对齐）
            _mask = train_df[_col].notna()
            _dates = train_df.loc[_mask, "date"]
            _n_train = int(_mask.sum())
            if _n_train == 0:
                continue
            # predictions 对应全量 monthly_df 的非空行，取 train_df 尾部子集
            _n_available = min(_n_train, len(_cr.predictions))
            _preds = _cr.predictions[-_n_available:]
            _aligned_dates = _dates.iloc[-_n_available:]
            for _d, _v in zip(_aligned_dates, _preds, strict=False):
                if _d is not None and _v is not None and not (isinstance(_v, float) and math.isnan(_v)):
                    _ts = pd.Timestamp(_d)
                    _summed[_ts] = _summed.get(_ts, 0.0) + float(_v)
        if _summed:
            _backtest_predictions = pd.Series(_summed)

    from ..domain.registry import build_available_models

    result = {
        "sourceConfig": source_config,
        "runtimeConfig": runtime_config,
        "failed_models": get_last_failed_models(),
        "controls": {
            "horizon": horizon,
            "model_mode": model_mode,
            "history_window": history_window,
            "target_month": forecast_start_month,
            "seasonal_period": seasonal_period,
            "min_train_size": int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"]),
            # rolling_mean_window 已随 RollingMean 模型移除
            "residual_correction_enabled": bool(
                runtime_config.get("residual_correction_enabled", DEFAULT_RUNTIME_CONFIG["residual_correction_enabled"])
            ),
            "ensemble_max_models": int(
                runtime_config.get("ensemble_max_models") or DEFAULT_RUNTIME_CONFIG["ensemble_max_models"]
            ),
            "model_strategy": "bottom_up",
            "recommended_model_mode": "",
            "recommended_model_reason": None,
            "model_recommendations": model_recommendations,
            "chart_focus": runtime_config.get("chart_focus", DEFAULT_RUNTIME_CONFIG["chart_focus"]),
            "chart_metric_mode": runtime_config.get("chart_metric_mode", DEFAULT_RUNTIME_CONFIG["chart_metric_mode"]),
            "chart_show_fitted_lines": bool(
                runtime_config.get("chart_show_fitted_lines", DEFAULT_RUNTIME_CONFIG["chart_show_fitted_lines"])
            ),
            "chart_show_country_share": bool(
                runtime_config.get("chart_show_country_share", DEFAULT_RUNTIME_CONFIG["chart_show_country_share"])
            ),
            "available_models": build_available_models(),
            "available_horizons": runtime_config.get(
                "available_horizons", DEFAULT_RUNTIME_CONFIG["available_horizons"]
            ),
            "available_history_windows": runtime_config.get(
                "available_history_windows", DEFAULT_RUNTIME_CONFIG["available_history_windows"]
            ),
            "available_target_months": available_target_months,
            "available_backcast_months": available_actual_months,
            "available_seasonal_periods": runtime_config.get(
                "available_seasonal_periods", DEFAULT_RUNTIME_CONFIG["available_seasonal_periods"]
            ),
            "available_seasonal_models": [
                {"label": "加法模型", "value": "additive"},
                {"label": "乘法模型", "value": "multiplicative"},
            ],
            "default_backcast_targets": default_backcast_targets,
        },
        "summary": {
            "quality": {
                **quality,
                "decay_mape": None,
                "segment_mape": None,
                "trend_signal": None,
            },
            "selected_model": "自下而上加总（9国独立预测）",
            "target_month": forecast_start_month,
            "total_forecast": total_forecast_value,
            "confidence_level": forecast_interval["confidence_level"],
            "selected_model_metrics": {
                "mape": _agg_mape,
                "mae": _agg_mae,
                "rmse": _agg_rmse,
                "mbe": None,
                "peak_deviation": None,
                "decay_mape": None,
                "segment_mape": None,
                "trend_signal": None,
                "train_mape": _agg_train_mape,
                "train_mae": _agg_train_mae,
                "train_rmse": _agg_train_rmse,
                "test_mape": _agg_test_mape,
                "test_mae": _agg_test_mae,
                "test_rmse": _agg_test_rmse,
            },
            "country_forecast": country_forecast_dict,
            "used_columns": used_columns,
            "unused_columns": unused_columns,
            "forecast_compare": {
                "previous_total_forecast": float(last_actual),
                "forecast_change": float(forecast_change),
            },
            "summary_text": summary_text,
        },
        "forecastInterval": forecast_interval,
        "forecastScenarios": forecast_scenarios,
        "forecastVersion": forecast_version,
        "forecastVersionList": saved_version_list,
        "biasReviewPreview": bias_review_preview,
        "forecastRows": [
            {
                "target_month": forecast_start_month,
                "country": country,
                "country_forecast": value,
            }
            for country, value in country_forecast_dict.items()
        ],
        "modelRows": model_rows,
        "fieldUsageRows": _json_safe(
            pd.DataFrame(
                {
                    "used_columns": pd.Series(used_columns, dtype=object),
                    "unused_columns": pd.Series(unused_columns, dtype=object),
                }
            ).to_dict(orient="records")
        ),
        "unusedFieldRows": _json_safe(ranked_unused.to_dict(orient="records")),
        "seriesDiagnostics": _json_safe([asdict(item) for item in series_diags]),
        "historyRows": history_rows,
        "dynamicFieldGroups": dynamic_field_groups,
        "dynamicFieldRows": dynamic_field_rows,
        "forecastBreakdownRows": forecast_breakdown_rows,
        "forecastTimelineRows": forecast_timeline_rows,
        "selectedModelInterpretation": _json_safe(selected_model_interpretation),
        "totalSeriesRows": build_total_line_rows(
            train_df,
            history_window,
            forecast_timeline_rows,
            target_col,
            backtest_predictions=_backtest_predictions,
        ),
        "countryStructureRows": build_country_line_rows(
            train_df, history_window, forecast_timeline_rows, target_col=target_col
        ),
        "seasonalDecomposition": decomposition,
        "seasonalDecompositionMap": seasonal_decomposition_map,
        "backcastRows": backcast_rows,
        "modelDetailMap": _json_safe(model_detail_map),
        "modelDiagnostics": _json_safe(model_diagnostics),
        "countryDiagnosticsMap": _json_safe(country_diagnostics_map),
        "countryAllModelsMap": _json_safe(country_all_models_map),  # 所有模型评估结果（诊断Tab对比用）
        "factorInfo": None,
    }

    # Bottom-Up 结果直接写入（已经是唯一路径）
    result["countryModelDetailMap"] = _json_safe(bu_result.country_model_detail_map)
    result["bottomUpTotalForecast"] = _json_safe(bu_result.total_forecast)
    result["bottomUpTotalTimeline"] = _json_safe(bu_result.total_forecast_values)

    # Top-Down 基准参照字段
    result["topDownTotalForecast"] = td_result.total_forecast
    result["topDownTotalTimeline"] = td_result.forecast_timeline
    result["topDownModelDetail"] = td_result.model_detail

    # ========== 层次调和 ==========
    result["reconciliationResults"] = _build_reconciliation(bu_result, td_result, monthly_df)

    # ── 异步写入模型性能日志 ──
    _total_model = ModelResult(
        model_name="自下而上加总",
        forecast=total_forecast_value,
        backtest_mape=_agg_mape if _agg_mape is not None else float("nan"),
        backtest_mae=_agg_mae if _agg_mae is not None else float("nan"),
        backtest_rmse=_agg_rmse if _agg_rmse is not None else float("nan"),
        predictions=pd.Series(dtype=float),
        residuals=pd.Series(dtype=float),
        diagnostics={},
    )
    log_performance_async(
        total_model=_total_model,
        target_col=target_col,
        actual_series=monthly_df[target_col],
        series_diags=series_diags,
        runtime_config=runtime_config,
    )

    return _json_safe(result)
