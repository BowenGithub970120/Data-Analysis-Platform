from __future__ import annotations

import logging
import math
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .constants import *
from .constants import _json_safe  # noqa: F401
from .stats import *
from .models import *
from .config import *
from .excel_parser import *
from .performance_logger import *
logger = logging.getLogger(__name__)

from .builders.table_builder import *
from .builders.table_builder import _safe_mbe, _safe_peak_deviation, _build_model_recommendation_metrics, _build_safe_dynamic_mapping  # noqa: F401
from .builders.chart_builder import *
from .builders.scenario_builder import *
from .builders.diagnostic_builder import *
from .builders.diagnostic_builder import _TIME_SERIES_FAMILIES  # noqa: F401
from .builders.version_builder import *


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


def calc_country_shares(monthly_df: pd.DataFrame, runtime_config: dict[str, Any]) -> pd.Series:
    window = int(runtime_config.get("country_share_window") or DEFAULT_RUNTIME_CONFIG["country_share_window"])
    country_cols = [c for c in COUNTRY_ORDER if c in monthly_df.columns]
    share_df = monthly_df[country_cols].tail(window).copy().dropna(how="all")
    if share_df.empty:
        return pd.Series(dtype=float)
    totals = share_df.sum(axis=1, min_count=1)
    share_df = share_df[totals > 0]
    totals = totals[totals > 0]
    if share_df.empty:
        return pd.Series(dtype=float)
    avg_share = share_df.div(totals, axis=0).mean(axis=0).clip(lower=0)
    return avg_share / avg_share.sum() if avg_share.sum() > 0 else pd.Series(dtype=float)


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
    # ── min_train_size 依据历史窗口动态调整，而非固定值 ───────────────
    # 核心逻辑：min_train_size = ceil(history_window / 2)，最小 6
    # 这样窗口 12→要求 6，18→要求 9，24→要求 12，36→要求 18，48→要求 24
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

    # ── Batch 5: 因子分析反哺预测 ─────────────────────────────────────
    # 当 use_factor_scores 开启且数据充足时，对 exogenous 特征做 PCA 降维，
    # 将因子得分列注入 train_df，作为新特征供 feature_regression 等模型使用。
    factor_info: dict[str, Any] = {}
    factor_cols: list[str] = []
    try:
        from .factor_bridge import compute_factor_scores, should_use_factor_scores

        if should_use_factor_scores(train_df, target_col, runtime_config):
            train_df, factor_cols, factor_info = compute_factor_scores(train_df, target_col=target_col)
            if factor_cols:
                logger.info("[factor_bridge] 注入 %d 个因子列: %s", len(factor_cols), factor_cols)
    except Exception:
        logger.exception("[factor_bridge] 因子得分计算失败，跳过（不影响主流程）")

    total_model, all_models, model_recommendations, recommended_model_mode = choose_total_model(
        train_df, model_mode, runtime_config, model_params=model_params, enabled_models=enabled_models
    )
    actual_series = train_df.set_index("date")[target_col].dropna()
    # ── 给每条推荐项补 MAPE / MBE / 峰值偏差 ───────────────────────────────
    # 训练阶段就能拿到 candidates_map，但 choose_total_model 没回传，
    # 这里用 all_models + name_map 反查 key，给 model_recommendations 注入指标，
    # 前端系统推荐卡可直接渲染。
    #
    # 关键修复：之前单一通过 `_rec_label_to_key.get(_m.model_name)` 反查，
    #           若 ModelResult.model_name 与 registry.get_name_map() 的 label 不一致
    #           （如手动构造的 model_name 含前后空格、注册表中 label 改了/有重复），
    #           就匹配不到，metrics 永远是 None。 现在做多路兜底：
    #             1) 主路：label→key
    #             2) 兜底 1：原 model_name 当 key 用
    #             3) 兜底 2：若 _rec.get("value")（key）能直接命中 candidates 也算
    # 此外在 metrics 注入失败时降级为 None 而不是抛异常，避免整个 report 失败。
    try:
        from .registry import insight_registry as _rec_registry

        _rec_label_to_key = {v: k for k, v in _rec_registry.get_name_map().items()}
        _candidates_map_for_metrics: dict[str, ModelResult] = {}
        for _m in all_models:
            # 兜底 1：label 反查
            _k = _rec_label_to_key.get(_m.model_name, _m.model_name)
            # 兜底 2：model_name 自身作为 key
            if _k not in _candidates_map_for_metrics:
                _candidates_map_for_metrics[_k] = _m
            # 兜底 3：normalize 后的 model_name（去空白、匹配已注册 key）
            _k_norm = _m.model_name.strip() if isinstance(_m.model_name, str) else _m.model_name
            if _k_norm not in _candidates_map_for_metrics:
                _candidates_map_for_metrics[_k_norm] = _m
        _metric_summary = _build_model_recommendation_metrics(_candidates_map_for_metrics, actual_series)
        for _rec in model_recommendations:
            _val = _rec.get("value")
            # 多路查找：优先 value（key）→ 兜底用 label
            _metrics = _metric_summary.get(_val) or _metric_summary.get(_rec.get("label")) or {}
            # 进一步：若 metrics 全是 None，尝试从 candidates_map 直接用 model_name 拿
            if not any(_metrics.get(k) is not None for k in ("mape", "mbe", "peak_deviation")):
                _fallback_model = next(
                    (_cm for _cm in all_models if _cm.model_name == _rec.get("label") or _cm.model_name == _val),
                    None,
                )
                if _fallback_model is not None:
                    _metrics = {
                        "mape": (
                            float(_fallback_model.backtest_mape)
                            if not np.isnan(_fallback_model.backtest_mape)
                            else None
                        ),
                        "mbe": _safe_mbe(_fallback_model, actual_series),
                        "peak_deviation": _safe_peak_deviation(_fallback_model, actual_series),
                    }
            _rec["mape"] = _metrics.get("mape")
            _rec["mbe"] = _metrics.get("mbe")
            _rec["peak_deviation"] = _metrics.get("peak_deviation")
    except Exception:
        logger.exception("为 model_recommendations 注入 MBE/峰值偏差 失败，忽略")
    # ── MAPE 衰减指标补算 ────────────────────────────────────────────────────
    from backend.services.analysis_engine.metrics import score_series

    decay_rate = float(runtime_config.get("mape_decay_rate", 0.0)) if runtime_config.get("mape_decay_enabled") else 0.0
    if total_model.predictions is not None and len(total_model.predictions) > 0:
        extra_metrics = score_series(actual_series, total_model.predictions, decay=decay_rate)
        if extra_metrics.get("decay_mape") is not None:
            total_model.backtest_decay_mape = extra_metrics["decay_mape"]
        if extra_metrics.get("segment_mape") is not None:
            total_model.backtest_segment_mape = extra_metrics["segment_mape"]
        if extra_metrics.get("trend_signal") is not None:
            total_model.backtest_trend_signal = extra_metrics["trend_signal"]
    backtest_table = build_backtest_table(actual_series, all_models)
    shares = calc_country_shares(monthly_df, runtime_config)
    # 始终生成至少12期预测，前端通过 forecastHorizon 控制展示数量
    effective_horizon = max(horizon, 12)
    forecast_values = iterative_forecast(monthly_df, total_model, effective_horizon, runtime_config)
    total_model.forecast = float(forecast_values[0])
    # ── 性能日志（异步写入，异常不影响主流程）────────────────────────────────
    _log_performance_async(total_model, target_col, actual_series, series_diags, runtime_config)
    country_forecast = allocate_country_forecast(total_model.forecast, shares)

    # ── 每模型详细结果（供前端免训练切换展示）─────────────────────
    # 每个 enabled 模型都缓存一份「完整的展示数据」，这样前端切模型时可以直接
    # 从 modelDetailMap[modelKey] 拉出区间 / 走势图 / 国别份额 / 诊断图等，
    # 不需要重跑训练 / 也不需要再次调 /report。
    from .registry import insight_registry as _registry

    _name_map = _registry.get_name_map()
    _label_to_key = {v: k for k, v in _name_map.items()}
    model_detail_map: dict[str, dict[str, Any]] = {}
    # 缓存每模型的完整预测序列（effective_horizon 长），第二阶段填图表用
    _model_forecast_vals_cache: dict[str, list[float]] = {}
    for model in all_models:
        en_key = _label_to_key.get(model.model_name, model.model_name)
        try:
            # 注意：必须用 effective_horizon 而不是 horizon，
            # 否则和主模型 forecast_timeline_rows 长度对不上，前端切到该模型时走势图会少几期
            m_forecast_vals = iterative_forecast(monthly_df, model, effective_horizon, runtime_config)
            m_forecast = float(m_forecast_vals[0])
        except Exception:
            m_forecast = (
                float(model.predictions.iloc[-1])
                if model.predictions is not None and len(model.predictions) > 0
                else 0.0
            )
            m_forecast_vals = [m_forecast]
        m_country = allocate_country_forecast(m_forecast, shares)
        _model_forecast_vals_cache[en_key] = list(m_forecast_vals)
        model_detail_map[en_key] = {
            "model_key": en_key,
            "model_name": model.model_name,
            "forecast_value": m_forecast,
            "forecast_values_timeline": [float(v) for v in m_forecast_vals],
            "metrics": {
                "mape": float(model.backtest_mape) if not np.isnan(model.backtest_mape) else None,
                "mae": float(model.backtest_mae) if not np.isnan(model.backtest_mae) else None,
                "rmse": float(model.backtest_rmse) if not np.isnan(model.backtest_rmse) else None,
                "mbe": _safe_mbe(model, actual_series),
                "peak_deviation": _safe_peak_deviation(model, actual_series),
            },
            "country_forecast": m_country,
            "error_message": getattr(model, "error_message", None),
            "status": getattr(model, "status", "success"),
        }
    latest_date = monthly_df["date"].dropna().max()
    latest_actual_month = latest_date.strftime("%Y-%m")
    default_target_month = (latest_date + pd.offsets.MonthEnd(1)).strftime("%Y-%m")
    effective_target_month = target_month or default_target_month
    latest_period = latest_date.to_period("M")
    target_period = pd.Period(effective_target_month, freq="M")
    forecast_start_period = latest_period + 1
    forecast_start_month = forecast_start_period.strftime("%Y-%m")
    required_horizon = max(
        1, (target_period.year - latest_period.year) * 12 + (target_period.month - latest_period.month)
    )
    if len(forecast_values) < required_horizon:
        forecast_values = iterative_forecast(monthly_df, total_model, required_horizon, runtime_config)
    confidence_level = calc_confidence_level(total_model)
    forecast_interval = build_forecast_interval(total_model.forecast, total_model, confidence_level, runtime_config)
    forecast_scenarios = build_forecast_scenarios(
        total_model.forecast, forecast_interval, runtime_config, target_col=target_col
    )
    forecast_version = build_forecast_version(
        effective_target_month=effective_target_month,
        latest_actual_month=latest_actual_month,
        model_mode=model_mode,
        history_window=history_window,
        horizon=horizon,
        total_model=total_model,
        forecast_interval=forecast_interval,
        forecast_scenarios=forecast_scenarios,
        runtime_config=runtime_config,
    )
    saved_version_list = build_saved_version_list(forecast_version, runtime_config)
    summary_text = build_research_summary_text(
        total_model,
        country_forecast,
        series_diags,
        used_columns,
        unused_columns,
        quality["missing_by_column"],
        effective_target_month,
        confidence_level,
    )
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
        total_model.forecast,
        country_forecast,
        target_col=target_col,
        target_label=target_label,
    )
    forecast_timeline_rows = build_forecast_timeline(
        forecast_start_month, forecast_values, shares, target_col=target_col, target_label=target_label
    )
    selected_model_interpretation = build_selected_model_interpretation(
        total_model, effective_target_month, confidence_level
    )
    decomposition = seasonal_decompose_series(monthly_df.set_index("date")[target_col], runtime_config)
    # 动态获取国家列：从 monthly_df 中提取 COUNTRY_ORDER 之外的非日期/非目标列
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
    # 构建 source_labels：优先 COUNTRY_LABELS，再从数据库获取 region_name
    _source_labels = {target_col: target_label, **COUNTRY_LABELS}
    _missing_labels = [k for k in _country_keys if k not in _source_labels]
    if _missing_labels:
        try:
            import sqlite3

            from .history_table import _get_market_insight_db_path

            db_path = _get_market_insight_db_path()
            if db_path.exists():
                with sqlite3.connect(str(db_path), timeout=10) as _conn:
                    # P1-12: 预加载所有 region_name → 一次查询替代 N 次重复查询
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
                    # 仍未找到的，用 key 本身作为 label
                    for _key in _missing_labels:
                        if _key not in _source_labels:
                            _source_labels[_key] = _key
        except Exception as _exc:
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
    effective_backcast_targets = (
        default_backcast_targets
        if backcast_targets is None
        else [item for item in backcast_targets if item in available_actual_months]
    )
    backcast_rows = [
        run_backcast_for_target(monthly_df, model_mode, item, runtime_config) for item in effective_backcast_targets
    ]
    bias_review_preview = build_bias_review_preview(backcast_rows, runtime_config)
    model_rows = [
        _json_safe(
            {
                "model_name": model.model_name,
                "backtest_mape": model.backtest_mape,
                "backtest_mae": model.backtest_mae,
                "backtest_rmse": model.backtest_rmse,
                "backtest_mbe": _safe_mbe(model, actual_series),
                "backtest_peak_deviation": _safe_peak_deviation(model, actual_series),
                "error_message": getattr(model, "error_message", None),
                "status": getattr(model, "status", "success"),
                **model.diagnostics,
            }
        )
        for model in all_models
    ]
    last_actual = monthly_df[target_col].dropna().iloc[-1]
    forecast_change = total_model.forecast - float(last_actual)

    # ── 第二阶段：用第一阶段缓存的 forecast_values_timeline，给每个模型补全图表数据 ──
    # 之所以分两阶段：effective_horizon / forecast_start_month / confidence_level /
    # shares 这些变量是在主流程里计算的，必须等主流程跑完才能喂给每模型。
    # 补全字段：
    #   forecast_timeline_rows → 预测时间线（前端 InsightOverviewTab）
    #   total_line_rows        → 进口量走势图（实际 + 拟合 + 预测）
    #   country_line_rows      → 国别份额走势图
    #   forecast_interval      → 预测区间（lower/upper/uncertainty_level）
    #   model_diagnostics      → 模型诊断图（残差直方图 / ACF / 相空间等）
    for _model in all_models:
        _en_key = _label_to_key.get(_model.model_name, _model.model_name)
        if _en_key not in model_detail_map:
            continue
        _m_vals = _model_forecast_vals_cache.get(_en_key) or [_model.forecast]
        try:
            _m_timeline_rows = build_forecast_timeline(
                forecast_start_month,
                _m_vals,
                shares,
                target_col=target_col,
                target_label=target_label,
            )
        except Exception:
            _m_timeline_rows = []
        try:
            _m_total_line_rows = build_total_line_rows(
                train_df,
                history_window,
                _m_timeline_rows,
                target_col,
                backtest_predictions=_model.predictions,
            )
        except Exception:
            _m_total_line_rows = []
        try:
            _m_country_line_rows = build_country_line_rows(
                train_df, history_window, _m_timeline_rows, target_col=target_col
            )
        except Exception:
            _m_country_line_rows = []
        try:
            _m_interval = build_forecast_interval(_model.forecast, _model, confidence_level, runtime_config)
        except Exception:
            _m_interval = {
                "point_forecast": float(_model.forecast),
                "lower_bound": float(_model.forecast),
                "upper_bound": float(_model.forecast),
                "confidence_level": 0.0,
                "interval_width": 0.0,
                "uncertainty_level": "high",
                "explanation": "区间估算失败",
            }
        try:
            _m_diagnostics = build_model_diagnostics(_model, actual_series, nlags=20)
        except Exception:
            logger.exception(
                "calculate_market_insight: build_model_diagnostics 失败 model=%s key=%s", _model.model_name, _en_key
            )
            # 即使诊断构建失败，也要为已知的时间序列族模型保留 is_time_series=True
            # 否则前端 hasAnyTimeSeriesDiagnostics（useMultiModelChartRenderer.ts:151）
            # 会因缺少该字段而隐藏整个多模型诊断区域
            _model_family = str(_registry.get_meta_map().get(_model.model_name, {}).get("family", "unknown"))
            _m_diagnostics = {
                "is_time_series": _model_family in _TIME_SERIES_FAMILIES,
                "model_family": _model_family,
            }
        # 序列化安全（pd.Timestamp / numpy 等转 python 原生）
        model_detail_map[_en_key]["forecast_timeline_rows"] = _json_safe(_m_timeline_rows)
        model_detail_map[_en_key]["total_line_rows"] = _json_safe(_m_total_line_rows)
        model_detail_map[_en_key]["country_line_rows"] = _json_safe(_m_country_line_rows)
        model_detail_map[_en_key]["forecast_interval"] = _json_safe(_m_interval)
        model_detail_map[_en_key]["model_diagnostics"] = _json_safe(_m_diagnostics)
    result = {
        "sourceConfig": source_config,
        "runtimeConfig": runtime_config,
        # ── 本次训练 backtest 失败的模型 key 列表（前端可展示给用户）──
        # 例如 ARIMA 族在某些边界数据下会失败；这里给用户透明的"为什么没结果"
        "failed_models": get_last_failed_models(),
        "controls": {
            "horizon": horizon,
            "model_mode": model_mode,
            "history_window": history_window,
            "target_month": forecast_start_month,
            "seasonal_period": seasonal_period,
            "seasonal_model": seasonal_model,
            "min_train_size": int(runtime_config.get("min_train_size") or DEFAULT_RUNTIME_CONFIG["min_train_size"]),
            "backtest_horizon": int(
                runtime_config.get("backtest_horizon") or DEFAULT_RUNTIME_CONFIG["backtest_horizon"]
            ),
            "rolling_mean_window": int(
                runtime_config.get("rolling_mean_window") or DEFAULT_RUNTIME_CONFIG["rolling_mean_window"]
            ),
            "country_share_window": int(
                runtime_config.get("country_share_window") or DEFAULT_RUNTIME_CONFIG["country_share_window"]
            ),
            "interval_min_ratio": float(
                runtime_config.get("interval_min_ratio") or DEFAULT_RUNTIME_CONFIG["interval_min_ratio"]
            ),
            "scenario_optimistic_pct": float(
                runtime_config.get("scenario_optimistic_pct") or DEFAULT_RUNTIME_CONFIG["scenario_optimistic_pct"]
            ),
            "scenario_pessimistic_pct": float(
                runtime_config.get("scenario_pessimistic_pct") or DEFAULT_RUNTIME_CONFIG["scenario_pessimistic_pct"]
            ),
            "feature_lag_options": runtime_config.get(
                "feature_lag_options", DEFAULT_RUNTIME_CONFIG["feature_lag_options"]
            ),
            "selected_feature_lags": runtime_config.get(
                "selected_feature_lags", DEFAULT_RUNTIME_CONFIG["selected_feature_lags"]
            ),
            "feature_rolling_windows": runtime_config.get(
                "feature_rolling_windows", DEFAULT_RUNTIME_CONFIG["feature_rolling_windows"]
            ),
            "feature_calendar_enabled": bool(
                runtime_config.get("feature_calendar_enabled", DEFAULT_RUNTIME_CONFIG["feature_calendar_enabled"])
            ),
            "feature_include_arrive": bool(
                runtime_config.get("feature_include_arrive", DEFAULT_RUNTIME_CONFIG["feature_include_arrive"])
            ),
            "feature_include_shipment": bool(
                runtime_config.get("feature_include_shipment", DEFAULT_RUNTIME_CONFIG["feature_include_shipment"])
            ),
            "feature_include_price": bool(
                runtime_config.get("feature_include_price", DEFAULT_RUNTIME_CONFIG["feature_include_price"])
            ),
            "residual_correction_enabled": bool(
                runtime_config.get("residual_correction_enabled", DEFAULT_RUNTIME_CONFIG["residual_correction_enabled"])
            ),
            "ensemble_max_models": int(
                runtime_config.get("ensemble_max_models") or DEFAULT_RUNTIME_CONFIG["ensemble_max_models"]
            ),
            "model_strategy": "recommended"
            if model_mode == "recommended"
            else "manual"
            if model_mode != "auto"
            else "auto",
            "recommended_model_mode": recommended_model_mode,
            "recommended_model_reason": model_recommendations[0]["reason"] if model_recommendations else None,
            "model_recommendations": model_recommendations,
            "chart_focus": runtime_config.get("chart_focus", DEFAULT_RUNTIME_CONFIG["chart_focus"]),
            "chart_metric_mode": runtime_config.get("chart_metric_mode", DEFAULT_RUNTIME_CONFIG["chart_metric_mode"]),
            "chart_show_forecast_band": bool(
                runtime_config.get("chart_show_forecast_band", DEFAULT_RUNTIME_CONFIG["chart_show_forecast_band"])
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
                "decay_mape": total_model.backtest_decay_mape,
                "segment_mape": total_model.backtest_segment_mape,
                "trend_signal": total_model.backtest_trend_signal,
            },
            "selected_model": total_model.model_name,
            "target_month": forecast_start_month,
            "total_forecast": total_model.forecast,
            "confidence_level": confidence_level,
            "selected_model_metrics": {
                "mape": total_model.backtest_mape,
                "mae": total_model.backtest_mae,
                "rmse": total_model.backtest_rmse,
                "mbe": _safe_mbe(total_model, actual_series),
                "peak_deviation": _safe_peak_deviation(total_model, actual_series),
                **total_model.diagnostics,
                "decay_mape": total_model.backtest_decay_mape,
                "segment_mape": total_model.backtest_segment_mape,
                "trend_signal": total_model.backtest_trend_signal,
            },
            "country_forecast": country_forecast.to_dict(),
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
            for country, value in country_forecast.items()
        ],
        "modelRows": model_rows,
        "backtestRows": _json_safe(backtest_table.to_dict(orient="records")),
        "fieldUsageRows": _json_safe(
            pd.DataFrame(
                {
                    "used_columns": pd.Series(used_columns, dtype=object),
                    "unused_columns": pd.Series(unused_columns, dtype=object),
                }
            ).to_dict(orient="records")
        ),
        "unusedFieldRows": _json_safe(ranked_unused.to_dict(orient="records")),
        "archiveRows": [],
        "seriesDiagnostics": _json_safe([asdict(item) for item in series_diags]),
        "featurePool": [],
        "historyRows": history_rows,
        "dynamicFieldGroups": dynamic_field_groups,
        "dynamicFieldRows": dynamic_field_rows,
        "forecastBreakdownRows": forecast_breakdown_rows,
        "forecastTimelineRows": forecast_timeline_rows,
        "selectedModelInterpretation": _json_safe(selected_model_interpretation),
        "totalSeriesRows": build_total_line_rows(
            train_df, history_window, forecast_timeline_rows, target_col, backtest_predictions=total_model.predictions
        ),
        "countryStructureRows": build_country_line_rows(
            train_df, history_window, forecast_timeline_rows, target_col=target_col
        ),
        "seasonalDecomposition": decomposition,
        "seasonalDecompositionMap": seasonal_decomposition_map,
        "backcastRows": backcast_rows,
        "modelDetailMap": _json_safe(model_detail_map),
        "modelDiagnostics": build_model_diagnostics(total_model, actual_series, nlags=20),
        "factorInfo": _json_safe(factor_info) if factor_info else None,
    }

    # ── 自下而上分国预测（附加增强，不影响合计层结果）──────────────────
    # 注意：country_models 仅控制是否执行分国预测；合计层由 model_mode 参数决定。
    # 如果 model_mode == "bottom_up"，则直接走 run_bottom_up_forecast，结果格式与合计层兼容。
    if country_models is not None:
        try:
            from .country_forecast import run_bottom_up_forecast

            bu_runtime_config = {**runtime_config, "target_col": target_col, "history_window": history_window}
            bu_result = run_bottom_up_forecast(
                monthly_df=monthly_df,
                country_models=country_models,
                runtime_config=bu_runtime_config,
                history_window=history_window,
                horizon=effective_horizon,
                progress_callback=progress_callback,
            )
            result["countryModelDetailMap"] = _json_safe(bu_result.country_model_detail_map)
            result["bottomUpTotalForecast"] = _json_safe(bu_result.total_forecast)
            result["bottomUpTotalTimeline"] = _json_safe(bu_result.total_forecast_values)
        except Exception:
            logger.exception("自下而上分国预测失败，忽略（不影响合计层结果）")
            result["countryModelDetailMap"] = {}
            result["bottomUpTotalForecast"] = None
            result["bottomUpTotalTimeline"] = []
    else:
        result["countryModelDetailMap"] = {}
        result["bottomUpTotalForecast"] = None
        result["bottomUpTotalTimeline"] = []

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
    from .history_table import (
        _calculate_market_insight_from_sqlite,
        _get_available_history_sheets,
        _get_market_insight_db_path,
    )

    config = get_market_insight_source_config()
    data_source_mode = config.get("data_source_mode", "preset")
    selected_feature_columns = config.get("selected_feature_columns") or []
    get_market_insight_runtime_config()
    if horizon < 1 or horizon > 12:
        raise ValueError("预测期数仅支持 1-12 期")
    if history_window < 6 or history_window > 60:
        raise ValueError("历史窗口仅支持 6-60 期")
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


