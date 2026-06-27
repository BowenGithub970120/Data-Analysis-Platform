"""
自下而上分国预测：9国独立预测 → 加和得总进口量。

职责：
1. 对9国分别调用 choose_total_model（target_col 参数化）
2. 各国迭代预测
3. 加和得总进口预测
4. 返回结构含各国模型详情、总预测值、进度回调

不修改现有模型/注册器/特征工程，仅编排调用。
"""

from __future__ import annotations

import logging
import math
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from .constants import BOTTOM_UP_COUNTRIES, BOTTOM_UP_COUNTRY_LABELS, ModelResult  # noqa: F401
from .models import choose_total_model, iterative_forecast
from .registry import insight_registry

logger = logging.getLogger(__name__)

# ── 汇易网 region_name → col_key 映射（与 training_feature_plan._COUNTRY_ALIAS 对齐）──
_COUNTRY_COL_KEY_MAP = {
    "brazil": "brazil",
    "argentina": "argentina",
    "uruguay": "uruguay",
    "australia": "australia",
    "new_zealand": "new_zealand",
    "usa": "usa",
    "chile": "huiyi_country_智利",
    "bolivia": "huiyi_country_玻利维亚",
    "other_countries": "other_countries",
}

# 数据稀疏的国家，限制候选模型（避免 ARIMA/SARIMA 在短序列上崩溃）
_LIGHTWEAVE_COUNTRIES = {"chile", "bolivia"}
_LIGHTWEAVE_MODELS = {"seasonal_naive", "rolling_mean", "autoregressive"}


@dataclass
class CountryForecastResult:
    """单个国家的预测结果。"""

    country_key: str
    country_label: str
    col_key: str
    model_name: str
    model_key: str
    forecast_value: float
    forecast_values_timeline: list[float]
    backtest_mape: float | None
    backtest_mae: float | None
    backtest_rmse: float | None
    status: str  # "success" | "failed"
    error_message: str | None = None
    available_models: list[dict[str, str]] = field(default_factory=list)
    optimized_params: dict[str, Any] | None = None
    model_mode: str = "auto"
    enabled_models: list[str] | None = None
    model_params: dict[str, Any] | None = None


@dataclass
class BottomUpResult:
    """9国加和预测的完整结果。"""

    country_results: dict[str, CountryForecastResult]
    total_forecast: float
    total_forecast_values: list[float]  # 多步预测的时间线
    country_model_detail_map: dict[str, dict[str, Any]]  # 供前端展示


def _get_available_models_for_country(
    monthly_df: pd.DataFrame,
    col_key: str,
    runtime_config: dict[str, Any],
) -> list[dict[str, str]]:
    """获取该国可用的模型列表（过滤掉 is_eligible=False 的模型）。"""
    eligible_keys = insight_registry.get_eligible_models(monthly_df, col_key, runtime_config)
    name_map = insight_registry.get_name_map()
    return [{"value": k, "label": name_map.get(k, k)} for k in eligible_keys]


# ── 参数最优化：网格搜索 ──
def _auto_tune_params(
    monthly_df: pd.DataFrame,
    col_key: str,
    model_mode: str,
    runtime_config: dict[str, Any],
    existing_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """对该国数据做网格搜索，返回最优 ARIMA/SARIMA 参数。

    评分标准：AIC（理论依据）；网格范围：
      p: [0,3], d: [0,2], q: [0,3], P: [0,2], D: [0,1], Q: [0,2]
    如果已有 existing_params，用它缩小搜索范围（±2 邻域）。
    超时 30s 返回当前最优。
    """
    import time

    from statsmodels.tsa.statespace.sarimax import SARIMAX

    series = monthly_df[col_key].dropna().astype(float)
    if len(series) < 12:
        logger.warning("国家 %s 样本不足 (%d)，跳过自动调参", col_key, len(series))
        return existing_params or {}

    seasonal_period = runtime_config.get("seasonal_period", 12)

    # 根据已有参数缩小搜索空间
    if existing_params and existing_params.get("p") is not None:
        cp = int(existing_params["p"])
        p_range = range(max(0, cp - 2), cp + 3)
    else:
        p_range = range(0, 4)
    if existing_params and existing_params.get("d") is not None:
        cd = int(existing_params["d"])
        d_range = range(max(0, cd - 1), min(3, cd + 2))
    else:
        d_range = range(0, 3)
    if existing_params and existing_params.get("q") is not None:
        cq = int(existing_params["q"])
        q_range = range(max(0, cq - 2), cq + 3)
    else:
        q_range = range(0, 4)
    if existing_params and existing_params.get("P") is not None:
        cP = int(existing_params["P"])
        P_range = range(max(0, cP - 1), cP + 2)
    else:
        P_range = range(0, 3)
    if existing_params and existing_params.get("D") is not None:
        cD = int(existing_params["D"])
        D_range = range(max(0, cD - 1), min(2, cD + 2))
    else:
        D_range = range(0, 2)
    if existing_params and existing_params.get("Q") is not None:
        cQ = int(existing_params["Q"])
        Q_range = range(max(0, cQ - 1), cQ + 2)
    else:
        Q_range = range(0, 3)

    best_aic = float("inf")
    best_params: dict[str, Any] = {}
    start_time = time.monotonic()
    timeout_s = 30.0
    searched = 0

    for p in p_range:
        for d in d_range:
            for q in q_range:
                for P in P_range:
                    for D in D_range:
                        for Q in Q_range:
                            if time.monotonic() - start_time > timeout_s:
                                logger.warning(
                                    "国家 %s 自动调参超时 (%d 组已搜索)，返回当前最优 AIC=%.2f",
                                    col_key, searched, best_aic,
                                )
                                return {**best_params, "_tuned": True, "_searched": searched}
                            try:
                                order = (p, d, q)
                                seasonal_order = (P, D, Q, seasonal_period)
                                model = SARIMAX(
                                    series,
                                    order=order,
                                    seasonal_order=seasonal_order,
                                    enforce_stationarity=False,
                                    enforce_invertibility=False,
                                )
                                fitted = model.fit(disp=False)
                                searched += 1
                                if fitted.aic < best_aic:
                                    best_aic = fitted.aic
                                    best_params = {
                                        "p": p, "d": d, "q": q,
                                        "P": P, "D": D, "Q": Q,
                                    }
                            except Exception:
                                continue

    if best_params:
        best_params["_tuned"] = True
        best_params["_searched"] = searched
        best_params["_best_aic"] = round(best_aic, 2)
        logger.info(
            "国家 %s 自动调参完成: %s (AIC=%.2f, 搜索 %d 组)",
            col_key, best_params, best_aic, searched,
        )
        return best_params

    return existing_params or {}


def _predict_single_country(
    monthly_df: pd.DataFrame,
    country_key: str,
    country_config: dict[str, Any] | None,
    base_runtime_config: dict[str, Any],
    horizon: int,
) -> CountryForecastResult:
    """对单个国家执行预测。"""

    col_key = _COUNTRY_COL_KEY_MAP.get(country_key, country_key)
    country_label = BOTTOM_UP_COUNTRY_LABELS.get(country_key, country_key)

    # 裁剪到 history_window 窗口（与合计层一致）
    hw = base_runtime_config.get("history_window", 0)
    if hw and hw > 0:
        monthly_df = monthly_df.tail(hw).copy().reset_index(drop=True)

    # 合并 runtime_config，设置 target_col
    runtime_config = {**base_runtime_config, "target_col": col_key}

    # 获取该国模型配置
    model_mode = (country_config or {}).get("model_mode", "auto")
    enabled_models = (country_config or {}).get("enabled_models")
    model_params = (country_config or {}).get("model_params")
    optimize = (country_config or {}).get("optimize", False)

    # 稀疏数据国家裁剪模型
    if country_key in _LIGHTWEAVE_COUNTRIES and enabled_models is None:
        enabled_models = list(_LIGHTWEAVE_MODELS)

    # 检查目标列是否存在且有足够非空值
    if col_key not in monthly_df.columns:
        return CountryForecastResult(
            country_key=country_key,
            country_label=country_label,
            col_key=col_key,
            model_name="—",
            model_key="—",
            forecast_value=0.0,
            forecast_values_timeline=[0.0] * max(horizon, 1),
            backtest_mape=None,
            backtest_mae=None,
            backtest_rmse=None,
            status="failed",
            error_message=f"目标列 {col_key} 不存在于 monthly_df",
            model_mode=(country_config or {}).get("model_mode", "auto"),
            enabled_models=(country_config or {}).get("enabled_models"),
            model_params=(country_config or {}).get("model_params"),
        )

    non_null_count = monthly_df[col_key].notna().sum()
    min_train = max(6, math.ceil(runtime_config.get("min_train_size", 12)))

    if non_null_count < min_train:
        return CountryForecastResult(
            country_key=country_key,
            country_label=country_label,
            col_key=col_key,
            model_name="—",
            model_key="—",
            forecast_value=0.0,
            forecast_values_timeline=[0.0] * max(horizon, 1),
            backtest_mape=None,
            backtest_mae=None,
            backtest_rmse=None,
            status="failed",
            error_message=f"有效样本不足: {non_null_count} < {min_train}",
            model_mode=(country_config or {}).get("model_mode", "auto"),
            enabled_models=(country_config or {}).get("enabled_models"),
            model_params=(country_config or {}).get("model_params"),
        )

    # 对外生列做前向填充（解决多步预测时外生变量未来值缺失）
    df = monthly_df.copy()
    exclude_cols = {"date", col_key, "other_countries", "country_sum"}
    for col in df.columns:
        if col in exclude_cols:
            continue
        if pd.api.types.is_numeric_dtype(df[col]):
            df[col] = df[col].ffill()

    optimized_params: dict[str, Any] | None = None

    # ── 参数最优化：网格搜索最优 (p,d,q)(P,D,Q) ──
    if optimize and model_mode in ("auto", "recommended"):
        optimized_params = _auto_tune_params(
            df, col_key, model_mode, runtime_config, model_params
        )

    # 传递给 choose_total_model：optimized_params 优先，否则用 country_config 的手动参数
    used_params = optimized_params or model_params

    try:
        model, all_models, _, _ = choose_total_model(
            df,
            model_mode=model_mode,
            runtime_config=runtime_config,
            enabled_models=enabled_models,
            model_params=used_params,
        )

        effective_horizon = max(horizon, 12)
        forecast_values = iterative_forecast(df, model, effective_horizon, runtime_config)

        # 获取可用模型列表（供前端下拉）
        available_models = _get_available_models_for_country(df, col_key, runtime_config)

        # 反查 model_key
        name_map = insight_registry.get_name_map()
        reverse_map = {v: k for k, v in name_map.items()}
        model_key = reverse_map.get(model.model_name, model.model_name)

        return CountryForecastResult(
            country_key=country_key,
            country_label=country_label,
            col_key=col_key,
            model_name=model.model_name,
            model_key=model_key,
            forecast_value=float(forecast_values[0]),
            forecast_values_timeline=[float(v) for v in forecast_values],
            backtest_mape=float(model.backtest_mape) if not np.isnan(model.backtest_mape) else None,
            backtest_mae=float(model.backtest_mae) if not np.isnan(model.backtest_mae) else None,
            backtest_rmse=float(model.backtest_rmse) if not np.isnan(model.backtest_rmse) else None,
            status=getattr(model, "status", "success"),
            error_message=getattr(model, "error_message", None),
            available_models=available_models,
            model_mode=model_mode,
            enabled_models=enabled_models,
            model_params=model_params,
            optimized_params=optimized_params,
        )

    except Exception as exc:
        logger.exception("国家 %s 预测失败: %s", country_key, exc)
        return CountryForecastResult(
            country_key=country_key,
            country_label=country_label,
            col_key=col_key,
            model_name="—",
            model_key="—",
            forecast_value=0.0,
            forecast_values_timeline=[0.0] * max(horizon, 1),
            backtest_mape=None,
            backtest_mae=None,
            backtest_rmse=None,
            status="failed",
            error_message=str(exc),
            model_mode=model_mode,
            enabled_models=enabled_models,
            model_params=model_params,
            optimized_params=optimized_params,
        )


def run_bottom_up_forecast(
    monthly_df: pd.DataFrame,
    country_models: dict[str, dict] | None,
    runtime_config: dict[str, Any],
    history_window: int,
    horizon: int,
    progress_callback: Callable[[int, int, str], None] | None = None,
) -> BottomUpResult:
    """9国独立预测，加和得总进口量。

    Args:
        monthly_df: 月频数据（含9国 col_key + 外生特征列）
        country_models: 各国模型配置 {country_key: {model_mode, enabled_models, model_params, optimize}}
        runtime_config: 运行时配置
        history_window: 历史窗口
        horizon: 预测步数
        progress_callback: 进度回调 (finished_count, total_count, current_country)

    Returns:
        BottomUpResult
    """
    total_countries = len(BOTTOM_UP_COUNTRIES)
    results: dict[str, CountryForecastResult] = {}

    # 9国之间并行（每国内部模型也并发）
    # max_workers=2 避免内存峰值过高（每国跑15模型×回测，4国同时跑容易 OOM）
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures: dict[Any, str] = {}
        for country_key in BOTTOM_UP_COUNTRIES:
            country_config = (country_models or {}).get(country_key)
            future = executor.submit(
                _predict_single_country,
                monthly_df,
                country_key,
                country_config,
                runtime_config,
                horizon,
            )
            futures[future] = country_key

        finished = 0
        for future in as_completed(futures):
            country_key = futures[future]
            if progress_callback:
                progress_callback(finished, total_countries, country_key)
            try:
                result = future.result()
                results[country_key] = result
            except Exception as exc:
                logger.exception("国家 %s 并行预测异常: %s", country_key, exc)
                results[country_key] = CountryForecastResult(
                    country_key=country_key,
                    country_label=BOTTOM_UP_COUNTRY_LABELS.get(country_key, country_key),
                    col_key=_COUNTRY_COL_KEY_MAP.get(country_key, country_key),
                    model_name="—",
                    model_key="—",
                    forecast_value=0.0,
                    forecast_values_timeline=[0.0] * max(horizon, 1),
                    backtest_mape=None,
                    backtest_mae=None,
                    backtest_rmse=None,
                    status="failed",
                    error_message=str(exc),
                    model_mode=(country_config or {}).get("model_mode", "auto") if country_config else "auto",
                    enabled_models=(country_config or {}).get("enabled_models") if country_config else None,
                    model_params=(country_config or {}).get("model_params") if country_config else None,
                )
            finished += 1
            if progress_callback:
                progress_callback(finished, total_countries, country_key)

    # 加和得总进口量
    total_forecast = sum(r.forecast_value for r in results.values())

    # 多步预测时间线加和
    max_timeline = max(
        (len(r.forecast_values_timeline) for r in results.values()),
        default=1,
    )
    total_timeline: list[float] = []
    for i in range(max_timeline):
        step_sum = sum(
            r.forecast_values_timeline[i] if i < len(r.forecast_values_timeline) else 0.0
            for r in results.values()
        )
        total_timeline.append(step_sum)

    # 构建 country_model_detail_map（供前端展示）
    detail_map: dict[str, dict[str, Any]] = {}
    for country_key, result in results.items():
        detail_map[country_key] = {
            "country_key": country_key,
            "country_label": result.country_label,
            "col_key": result.col_key,
            "model_name": result.model_name,
            "model_key": result.model_key,
            "forecast_value": result.forecast_value,
            "forecast_values_timeline": result.forecast_values_timeline,
            "backtest_mape": result.backtest_mape,
            "backtest_mae": result.backtest_mae,
            "backtest_rmse": result.backtest_rmse,
            "status": result.status,
            "error_message": result.error_message,
            "available_models": result.available_models,
            "model_mode": result.model_mode,
            "enabled_models": result.enabled_models,
            "model_params": result.model_params,
            "optimized_params": result.optimized_params,
        }

    return BottomUpResult(
        country_results=results,
        total_forecast=total_forecast,
        total_forecast_values=total_timeline,
        country_model_detail_map=detail_map,
    )
