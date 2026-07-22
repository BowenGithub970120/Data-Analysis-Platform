# ruff: noqa: F401

from __future__ import annotations

import logging
import math
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .config import (
    get_market_insight_runtime_config,
    get_market_insight_source_config,
)
from .constants import (
    BOTTOM_UP_COUNTRY_LABELS,
    COUNTRY_LABELS,
    DEFAULT_RUNTIME_CONFIG,
    ModelResult,
    SeriesDiagnostics,
    _json_safe,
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

# 从 models 层导入失败模型集合（前端 UI 可展示训练失败的模型列表）
from .models import get_last_failed_models
from .performance_logger import log_model_performance
from .reconciliation import run_all_reconciliations
from .stats import calc_series_diagnostics

logger = logging.getLogger(__name__)

from .builders.chart_builder import (
    build_country_line_rows,
    build_default_backcast_targets,
    build_total_line_rows,
    seasonal_decompose_series,
)
from .builders.diagnostic_builder import (
    _TIME_SERIES_FAMILIES,
    build_model_diagnostics,
)
from .builders.table_builder import (
    _build_model_recommendation_metrics,
    _build_safe_dynamic_mapping,
    _safe_mbe,
    _safe_peak_deviation,
    build_dynamic_field_payload,
    build_forecast_breakdown_rows,
    build_history_table,
)
from .builders.version_builder import (
    build_forecast_version,
    build_saved_version_list,
)


def _get_insight_name_map() -> dict[str, str]:
    """从注册器获取 key→label 映射（含 auto/recommended 外的所有注册模型）。"""
    from .registry import insight_registry

    return insight_registry.get_name_map()


def _build_available_models() -> list[dict[str, str]]:
    """从注册器构建可用模型列表，替代硬编码 MODEL_NAME_MAP。"""
    from .registry import insight_registry

    model_entries = insight_registry.list_models()
    return [
        {"label": "自动优选", "value": "auto"},
        {"label": "系统推荐", "value": "recommended"},
        *[{"label": m.label, "value": m.key} for m in model_entries],
    ]


def allocate_country_forecast(total_forecast: float, shares: pd.Series) -> pd.Series:
    if shares.empty or np.isnan(total_forecast):
        return pd.Series(dtype=float)
    country_pred = (shares * total_forecast).round(0)
    diff = round(total_forecast - country_pred.sum())
    if diff != 0 and len(country_pred) > 0:
        country_pred.iloc[0] += diff
    return country_pred.sort_values(ascending=False)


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

    model_detail_map = bu_result.country_model_detail_map

    # 构建 model_rows 从分国结果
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

    last_actual = float(monthly_df[target_col].dropna().iloc[-1]) if monthly_df[target_col].notna().any() else 0.0
    forecast_change = total_forecast_value - last_actual

    # ── Fix #7: 从分国结果填充 model_recommendations / backcast_rows / modelDiagnostics / bias_review_preview ──
    model_recommendations: list[dict[str, Any]] = []
    backcast_rows: list[dict[str, Any]] = []
    bias_review_preview: list[dict[str, Any]] = []
    model_diagnostics: dict[str, Any] = {}
    for _ck, _cr in bu_result.country_results.items():
        # model_recommendations：每国最佳模型推荐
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
        # backcast_rows：分国回测偏差行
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
        # bias_review_preview：偏差概览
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
        # modelDiagnostics：按国诊断指标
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

    # ── 分国深度诊断：为每国构建诊断图表数据（直方图/ACF/PACF/相空间）──
    country_diagnostics_map: dict[str, Any] = {}
    # ── 分国所有模型评估结果（用于诊断Tab展示所有模型对比）─────────────────
    country_all_models_map: dict[str, list[dict[str, Any]]] = {}
    for _ck, _cr in bu_result.country_results.items():
        # 构建所有模型评估结果（从 all_models 获取）
        if hasattr(_cr, "all_models_results") and _cr.all_models_results:
            country_all_models_map[_ck] = _cr.all_models_results
        # 如果没有 all_models_results，至少保存最优模型的结果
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
                logger.exception("Unexpected error in orchestrator")

                logger.exception("国家 %s 深度诊断构建失败", _cr.country_label)

    # ── Fix #9: 时间轴与置信区间（Bootstrap 替代简单±10%）──────────────────
    latest_date = monthly_df["date"].dropna().max()
    latest_actual_month = latest_date.strftime("%Y-%m")
    default_target_month = (latest_date + pd.offsets.MonthEnd(1)).strftime("%Y-%m")
    effective_target_month = target_month or default_target_month
    latest_period = latest_date.to_period("M")
    pd.Period(effective_target_month, freq="M")
    forecast_start_period = latest_period + 1
    forecast_start_month = forecast_start_period.strftime("%Y-%m")

    # Bootstrap 置信区间：按国收集残差时间序列作为采样池，避免 MAE 标量池化导致 CI 偏窄
    confidence_level = 0.8
    _bootstrap_done = False
    forecast_interval = {
        "point_forecast": total_forecast_value,
        "lower_bound": total_forecast_value,
        "upper_bound": total_forecast_value,
        "confidence_level": confidence_level,
    }
    try:
        from backend.services.analysis_engine.diagnostics import bootstrap_residuals as _bs_residuals

        _residuals_list: list[float] = []
        for _cr in bu_result.country_results.values():
            if _cr.status == "success" and _cr.residuals is not None:
                _residuals_list.extend(_cr.residuals)  # 残差时间序列池化，非 MAE 标量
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
        logger.exception("Unexpected error in orchestrator")

        logger.exception("Bootstrap CI 计算失败，回退至简单±10%")

    if not _bootstrap_done:
        _bootstrap_done = False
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
    saved_version_list: list[dict[str, Any]] = []
    summary_text = (
        f"自下而上加总预测：9国独立预测加总，总预测值 {total_forecast_value:.0f}，目标月份 {effective_target_month}。"
    )

    # ── 数据展示（保持不变）──────────────────────────────────────────
    safe_mapping = _build_safe_dynamic_mapping(
        monthly_df,
        {
            target_col: target_series_label,
            "arrive_actual": "到港当期值合计",
            "brazil": "巴西进口数量",
            "argentina": "阿根廷进口数量",
            "uruguay": "乌拉圭进口数量",
            "usa": "美国进口数量",
            "australia": "澳大利亚进口数量",
            "new_zealand": "新西兰进口数量",
            "other_countries": "其他国家进口数量",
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
    # 用 Bottom-Up 时间线构建 forecast_timeline_rows（归一化格式：每行 country + forecast_value）
    forecast_timeline_rows: list[dict[str, Any]] = []
    for i, val in enumerate(forecast_values):
        month_date = pd.Period(forecast_start_month, freq="M") + i
        month_str = month_date.strftime("%Y-%m")
        # 总进口
        forecast_timeline_rows.append(
            {
                "month": month_str,
                "country": "total_import",
                "country_label": COUNTRY_LABELS.get("total_import", "总计"),
                "forecast_value": float(val),
            }
        )
        # 分国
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
        "confidence_level": confidence_level,
        "explanation": "9国独立预测加总",
    }

    decomposition = seasonal_decompose_series(monthly_df.set_index("date")[target_col], runtime_config)
    # 动态获取国家列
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

            from .history_table import _get_market_insight_db_path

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
            logger.exception("Unexpected error in orchestrator")

            logger.exception("Suppressed error in result_builder")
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
            "available_models": _build_available_models(),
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
            "confidence_level": confidence_level,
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
    try:
        # 获取各国预测值映射
        country_forecasts_map: dict[str, float] = {}
        if bu_result and bu_result.country_results:
            for ck, cr in bu_result.country_results.items():
                country_forecasts_map[ck] = float(cr.forecast_value)

        # 获取总量预测
        bu_total = bu_result.total_forecast if bu_result else None
        td_total = (
            td_result.total_forecast
            if td_result and td_result.status == "success" and td_result.total_forecast is not None
            else None
        )

        # 调和前提：需要有效的 BU 总量和各国预测
        if bu_total is None or bu_total <= 0 or not country_forecasts_map:
            logger.warning("层次调和跳过：BU总量或各国预测数据不足")
            result["reconciliationResults"] = None
        else:
            # 获取历史残差数据（用于OLS和MinT）
            # 残差来自模型 hold-out backtest（不是纯 in-sample），对于 OLS 协方差估计是可接受的
            # 注：测试集残差只有 3-5 个点，远不够做 OLS（需要 N > K），因此优先用 backtest 残差
            historical_errors: dict[str, list[float]] = {}
            if bu_result and bu_result.country_results:
                for ck, cr in bu_result.country_results.items():
                    if cr.residuals and len(cr.residuals) >= 2:
                        historical_errors[ck] = list(cr.residuals)

            # ── 构建历史区间数据（v2 新增：对历史拟合值做调和） ──
            country_history: dict[str, list[float]] = {}
            history_months: list[str] = []
            if bu_result and bu_result.country_results:
                # 从第一个有 predictions 的国家获取月份标签
                for ck, cr in bu_result.country_results.items():
                    if cr.predictions and len(cr.predictions) >= 2:
                        country_history[ck] = list(cr.predictions)
                        if not history_months:
                            # 从 monthly_df["date"] 列获取最近 N 个月的历史标签
                            # 注意: monthly_df 的 index 是 reset_index 后的 RangeIndex，不能用于日期解析
                            n_hist = len(cr.predictions)
                            tail_dates = monthly_df.tail(n_hist)["date"]
                            history_months = [d.strftime("%Y-%m") for d in tail_dates]

            # TD 历史拟合值（v2 新增）
            td_history: list[float] | None = None
            if td_result and td_result.status == "success" and td_result.model is not None:
                try:
                    td_model = td_result.model
                    # ModelResult 有 predictions: pd.Series
                    if hasattr(td_model, "predictions") and td_model.predictions is not None:
                        td_preds = td_model.predictions
                        if len(td_preds) > 0:
                            # 截取与 country_history 相同长度
                            if country_history:
                                n_hist = len(next(iter(country_history.values())))
                                td_history = [float(v) for v in td_preds.values[-n_hist:]]
                except Exception as e:
                    logger.exception("Unexpected error in orchestrator")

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
            # ReconciliationResult 是 dataclass，用 asdict 转为 dict 后 JSON 序列化
            result["reconciliationResults"] = {
                algo: _json_safe(asdict(r)) for algo, r in reconciliation_results.items()
            }
    except Exception as e:
        logger.warning("层次调和失败（不影响主流程）: %s", e)
        result["reconciliationResults"] = None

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
    _log_performance_async(
        total_model=_total_model,
        target_col=target_col,
        actual_series=monthly_df[target_col],
        series_diags=series_diags,
        runtime_config=runtime_config,
    )

    return _json_safe(result)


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
    from .history_table import _calculate_market_insight_from_sqlite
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
    if model_mode not in {"auto", "recommended", *_get_insight_name_map()}:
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


def _log_performance_async(
    total_model: ModelResult,
    target_col: str,
    actual_series: pd.Series,
    series_diags: list[SeriesDiagnostics],
    runtime_config: dict[str, Any],
) -> None:
    """提取诊断指标，写入 model_performance_log（异常静默）。"""
    try:
        import threading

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
                    logger.exception("Suppressed error in result_builder")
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
        logger.exception("Suppressed error in result_builder")
        pass
