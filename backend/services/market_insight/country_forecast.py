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

from .constants import BOTTOM_UP_COUNTRIES, BOTTOM_UP_COUNTRY_LABELS, ModelResult, TopDownBenchmarkResult  # noqa: F401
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
    residuals: list[float] | None = None  # 模型残差（供诊断Tab深度图表）
    predictions: list[float] | None = None  # 模型预测值（供诊断Tab深度图表）
    degraded: bool = False  # auto 选出后 MAPE > 25% 标记退化
    close_runner_up: str | None = None  # CV MAPE 次优模型 label
    cv_mape_gap: float | None = None  # 最优与次优 CV MAPE 差值
    all_models_results: list[dict[str, Any]] | None = None  # 所有模型评估结果（用于诊断Tab对比）
    # ── 数据泄露修复：训练/测试集独立评估 ──
    train_mape: float | None = None  # 训练集回测 MAPE
    train_mae: float | None = None  # 训练集回测 MAE
    train_rmse: float | None = None  # 训练集回测 RMSE
    test_mape: float | None = None  # 留出测试集 MAPE（样本外）
    test_mae: float | None = None  # 留出测试集 MAE（样本外）
    test_rmse: float | None = None  # 留出测试集 RMSE（样本外）
    test_size: int = 0  # 测试集月数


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


# ── 参数最优化：Rolling CV 定阶（Batch 6）──
def _auto_tune_params(
    monthly_df: pd.DataFrame,
    col_key: str,
    model_mode: str,
    runtime_config: dict[str, Any],
    existing_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """对该国数据用 Rolling TS CV 选择最优 SARIMA 参数。

    Batch 6 改进：用 cv_order.cv_select_sarima_order 替代 AIC 网格搜索。
    候选阶数生成逻辑不变（网格范围 + existing_params 缩小），
    评分标准从 AIC 改为 Rolling CV RMSE。
    """
    from backend.services.analysis_engine.cv_order import cv_select_sarima_order

    series = monthly_df[col_key].dropna().astype(float)
    if len(series) < 12:
        logger.warning("国家 %s 样本不足 (%d)，跳过自动调参", col_key, len(series))
        return existing_params or {}

    seasonal_period = runtime_config.get("seasonal_period", 12)
    series_arr = series.values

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

    # 生成候选阶数列表（最多 50 组，防止 CV 爆炸）
    candidates: list[tuple[tuple[int, int, int], tuple[int, int, int, int]]] = []
    for p in p_range:
        for d in d_range:
            for q in q_range:
                for P in P_range:
                    for D in D_range:
                        for Q in Q_range:
                            candidates.append(((p, d, q), (P, D, Q, seasonal_period)))
                            if len(candidates) >= 50:
                                break
                        if len(candidates) >= 50:
                            break
                    if len(candidates) >= 50:
                        break
                if len(candidates) >= 50:
                    break
            if len(candidates) >= 50:
                break
        if len(candidates) >= 50:
            break

    if not candidates:
        return existing_params or {}

    # Rolling CV 选择最优阶数
    best_order, best_seasonal = cv_select_sarima_order(
        series=series_arr,
        candidate_orders=candidates,
        n_splits=3,
        fallback_order=((1, 0, 0), (0, 0, 0, seasonal_period)),
    )

    p, d, q = best_order
    P, D, Q, _ = best_seasonal
    best_params = {
        "p": p,
        "d": d,
        "q": q,
        "P": P,
        "D": D,
        "Q": Q,
        "_tuned": True,
        "_method": "rolling_cv",
        "_n_candidates": len(candidates),
    }
    logger.info(
        "国家 %s 自动调参完成 (CV): order=%s, seasonal=%s, 候选 %d 组",
        col_key,
        best_order,
        best_seasonal,
        len(candidates),
    )
    return best_params


def _compute_test_metrics(
    df: pd.DataFrame,
    split_idx: int,
    best_model_name: str,
    target_col: str,
    runtime_config: dict[str, Any],
) -> tuple[float | None, float | None, float | None, int]:
    """对最佳模型在完整 df 上做回测，仅取测试集部分 (idx >= split_idx) 计算 MAPE/MAE/RMSE。

    这样做的正确性：模型回测是 expanding window，从 [start_idx, n] 每一期都用截至该期的
    数据训练并预测一期。测试集上的预测从未见过测试期的"未来"，因此是真正的样本外评估。
    """
    if split_idx >= len(df):
        return None, None, None, 0

    try:
        instance = insight_registry.build(best_model_name)
    except Exception:
        return None, None, None, 0

    actual_series = df[target_col].dropna().astype(float)
    if len(actual_series) <= split_idx:
        return None, None, None, 0

    try:
        result = instance.backtest(df, target_col, runtime_config)
    except Exception:
        return None, None, None, 0

    if result.predictions.empty or result.residuals.empty:
        return None, None, None, 0

    # 对齐索引：predictions 和 residuals 的 index 与训练数据集对齐
    pred_vals = result.predictions.dropna().astype(float)
    actual_vals = actual_series.reindex(pred_vals.index).dropna()
    common_idx = pred_vals.index.intersection(actual_vals.index)

    # 取测试集部分（位置 >= split_idx）
    test_indices = [i for i, idx in enumerate(common_idx) if i >= split_idx]
    if not test_indices:
        return None, None, None, 0
    test_preds = pred_vals.iloc[test_indices]
    test_actuals = actual_vals.iloc[test_indices]

    test_size = len(test_preds)
    # MAPE
    mape_vals = []
    for a, p in zip(test_actuals, test_preds, strict=False):
        if a != 0 and not np.isnan(a) and not np.isnan(p):
            mape_vals.append(abs(a - p) / abs(a) * 100)
    test_mape = float(np.mean(mape_vals)) if mape_vals else None

    # MAE
    errors = abs(test_preds - test_actuals).dropna()
    test_mae = float(errors.mean()) if not errors.empty else None

    # RMSE
    sq_errors = (test_preds - test_actuals) ** 2
    sq_errors = sq_errors.dropna()
    test_rmse = float(np.sqrt(sq_errors.mean())) if not sq_errors.empty else None

    return test_mape, test_mae, test_rmse, test_size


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

    # 稀疏数据国家裁剪模型（仅当实际数据量不足24期时才限制）
    _SPARSE_MIN_DATA = 24
    if country_key in _LIGHTWEAVE_COUNTRIES and enabled_models is None:
        _country_data_count = 0
        if col_key in monthly_df.columns:
            _country_data_count = monthly_df[col_key].dropna().shape[0]
        if _country_data_count < _SPARSE_MIN_DATA:
            enabled_models = list(_LIGHTWEAVE_MODELS)
            logger.info(
                "稀疏国家 %s 数据仅 %d 期 < %d，限制为轻量模型：%s",
                country_key,
                _country_data_count,
                _SPARSE_MIN_DATA,
                _LIGHTWEAVE_MODELS,
            )
        else:
            logger.info(
                "稀疏国家 %s 数据充足 %d 期 >= %d，不限制模型",
                country_key,
                _country_data_count,
                _SPARSE_MIN_DATA,
            )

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

    # ── P0 前置：预计算训练/测试分割点 ──────────────────────────────
    # 在因子桥接前计算，以便 PCA 仅在训练集上拟合。
    min_test_for_split = max(2, int(len(df) * 0.15))
    train_size_for_factors = len(df) - min_test_for_split
    if train_size_for_factors < min_train:
        train_size_for_factors = 0  # 0 表示退回到全量（向后兼容）

    # ── 因子桥接：PCA 降维注入因子得分列 ──────────────────────────────
    # P2: 仅在训练集部分拟合 StandardScaler/PCA，避免测试集泄露
    factor_info: dict[str, Any] | None = None
    factor_cols: list[str] = []
    try:
        from .factor_bridge import compute_factor_scores, should_use_factor_scores

        if should_use_factor_scores(df, col_key, runtime_config):
            df, factor_cols, factor_info = compute_factor_scores(
                df,
                target_col=col_key,
                fit_end_idx=train_size_for_factors if train_size_for_factors > 0 else None,
            )
            logger.debug("国家 %s 注入 %d 个因子得分列", country_key, len(factor_cols))
    except Exception:
        logger.debug("国家 %s 因子桥接跳过（数据不足或异常）", country_key, exc_info=True)

    optimized_params: dict[str, Any] | None = None

    # ── 参数最优化：网格搜索最优 (p,d,q)(P,D,Q) ──
    if optimize and model_mode in ("auto", "recommended"):
        optimized_params = _auto_tune_params(df, col_key, model_mode, runtime_config, model_params)

    # 传递给 choose_total_model：optimized_params 优先，否则用 country_config 的手动参数
    used_params = optimized_params or model_params

    # ── 数据泄露修复 P0：使用预计算的训练/测试分割 ──────────────────
    # 模型仅在训练集上选择和评估，独立测试集用于样本外指标计算。
    split_idx_for_test = train_size_for_factors  # 已在因子桥接前预计算
    if split_idx_for_test <= 0:
        # 数据太少无法分割，退回到全量训练（向后兼容旧行为）
        train_df_full = df.copy()
        test_df = None
        split_idx_for_test = len(df)
    else:
        train_df_full = df.iloc[:split_idx_for_test].copy()
        test_df = df.iloc[split_idx_for_test:].copy()
        # split_idx_for_test already set from train_size_for_factors above

    try:
        model, all_models, _, _ = choose_total_model(
            train_df_full,
            model_mode=model_mode,
            runtime_config={**runtime_config, "train_mode": True},
            enabled_models=enabled_models,
            model_params=used_params,
        )

        # 直接使用传入的 horizon，不做强制覆盖（之前 max(horizon,12) 导致前后端行为不一致）
        forecast_values = iterative_forecast(df, model, horizon, runtime_config)

        # ── 独立测试集评估 ──────────────────────────────────────
        test_mape: float | None = None
        test_mae: float | None = None
        test_rmse: float | None = None
        test_size: int = 0
        name_map_tmp = insight_registry.get_name_map()
        reverse_map_tmp = {v: k for k, v in name_map_tmp.items()}
        best_key = reverse_map_tmp.get(model.model_name, model.model_name)
        if test_df is not None and len(test_df) >= 2 and best_key:
            test_mape, test_mae, test_rmse, test_size = _compute_test_metrics(
                df,
                split_idx_for_test,
                best_key,
                col_key,
                runtime_config,
            )
        # ── 训练集指标取自模型本身的回测结果 ──
        train_mape = float(model.backtest_mape) if not np.isnan(model.backtest_mape) else None
        train_mae = float(model.backtest_mae) if not np.isnan(model.backtest_mae) else None
        train_rmse = float(model.backtest_rmse) if not np.isnan(model.backtest_rmse) else None

        # 获取可用模型列表（供前端下拉）
        available_models = _get_available_models_for_country(df, col_key, runtime_config)

        # 反查 model_key
        name_map = insight_registry.get_name_map()
        reverse_map = {v: k for k, v in name_map.items()}
        model_key = reverse_map.get(model.model_name, model.model_name)

        # 捕获模型残差与预测值（供诊断Tab深度图表：直方图/ACF/PACF/相空间）
        residuals_list: list[float] | None = None
        predictions_list: list[float] | None = None
        try:
            if hasattr(model, "residuals") and model.residuals is not None:
                _res = model.residuals.dropna().astype(float)
                residuals_list = [float(v) for v in _res.values.tolist()]
            if hasattr(model, "predictions") and model.predictions is not None:
                _pred = model.predictions.dropna().astype(float)
                predictions_list = [float(v) for v in _pred.values.tolist()]
        except Exception:
            pass  # 非致命：residuals/predictions 缺失不影响预测值

        # 构建所有模型评估结果（用于诊断Tab展示所有模型对比）
        all_models_results: list[dict[str, Any]] | None = None
        if all_models:
            all_models_results = []
            for m in all_models:
                all_models_results.append(
                    {
                        "model_name": m.model_name,
                        "backtest_mape": float(m.backtest_mape) if not np.isnan(m.backtest_mape) else None,
                        "backtest_mae": float(m.backtest_mae) if not np.isnan(m.backtest_mae) else None,
                        "backtest_rmse": float(m.backtest_rmse) if not np.isnan(m.backtest_rmse) else None,
                        "status": getattr(m, "status", "success"),
                        "is_optimal": (m.model_name == model.model_name),
                    }
                )

        return CountryForecastResult(
            country_key=country_key,
            country_label=country_label,
            col_key=col_key,
            model_name=model.model_name,
            model_key=model_key,
            forecast_value=float(forecast_values[0]),
            forecast_values_timeline=[float(v) for v in forecast_values],
            backtest_mape=train_mape,
            backtest_mae=train_mae,
            backtest_rmse=train_rmse,
            status=getattr(model, "status", "success"),
            error_message=getattr(model, "error_message", None),
            available_models=available_models,
            model_mode=model_mode,
            enabled_models=enabled_models,
            model_params=model_params,
            optimized_params=optimized_params,
            residuals=residuals_list,
            predictions=predictions_list,
            degraded=getattr(model, "degraded", False),
            close_runner_up=getattr(model, "close_runner_up", None),
            cv_mape_gap=getattr(model, "cv_mape_gap", None),
            all_models_results=all_models_results,
            train_mape=train_mape,
            train_mae=train_mae,
            train_rmse=train_rmse,
            test_mape=test_mape,
            test_mae=test_mae,
            test_rmse=test_rmse,
            test_size=test_size,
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

        for finished, future in enumerate(as_completed(futures), start=1):
            country_key = futures[future]
            if progress_callback:
                progress_callback(finished - 1, total_countries, country_key)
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
            r.forecast_values_timeline[i] if i < len(r.forecast_values_timeline) else 0.0 for r in results.values()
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
            "train_mape": result.train_mape,
            "train_mae": result.train_mae,
            "train_rmse": result.train_rmse,
            "test_mape": result.test_mape,
            "test_mae": result.test_mae,
            "test_rmse": result.test_rmse,
            "test_size": result.test_size,
            "status": result.status,
            "error_message": result.error_message,
            "available_models": result.available_models,
            "model_mode": result.model_mode,
            "enabled_models": result.enabled_models,
            "model_params": result.model_params,
            "optimized_params": result.optimized_params,
            "residuals": result.residuals,
            "predictions": result.predictions,
            "degraded": result.degraded,
            "close_runner_up": result.close_runner_up,
            "cv_mape_gap": result.cv_mape_gap,
        }

    return BottomUpResult(
        country_results=results,
        total_forecast=total_forecast,
        total_forecast_values=total_timeline,
        country_model_detail_map=detail_map,
    )


def run_top_down_benchmark(
    monthly_df: pd.DataFrame,
    runtime_config: dict[str, Any],
    history_window: int,
    horizon: int,
) -> TopDownBenchmarkResult:
    """对 total_import 列独立建模，作为 Top-Down 基准参照系。

    失败时返回 status='failed' 的占位结果，不抛异常。
    """
    target_col = runtime_config.get("target_col", "total_import")

    try:
        # 裁剪窗口
        df = monthly_df.tail(history_window).copy().reset_index(drop=True) if history_window else monthly_df.copy()

        # 检查数据充足性
        if df[target_col].notna().sum() < 6:
            return TopDownBenchmarkResult(
                target_col=target_col,
                status="failed",
                error_message=f"有效样本不足: {df[target_col].notna().sum()} < 6",
            )

        # 复用现有模型选择逻辑
        model, all_models, _model_key_list, model_key = choose_total_model(
            df,
            model_mode="auto",
            runtime_config={**runtime_config, "target_col": target_col},
        )

        if model is None:
            return TopDownBenchmarkResult(
                target_col=target_col,
                status="failed",
                error_message="choose_total_model 返回 None（所有模型均不可用）",
            )

        # 迭代预测
        forecast_values = iterative_forecast(df, model, horizon, runtime_config)

        # 收集模型选择日志
        selection_log = _build_model_selection_log(model, all_models, model_key or "", model.model_name)

        # 构建模型详情
        model_detail: dict[str, Any] = {
            "model_name": model.model_name,
            "model_key": model_key,
            "forecast_value": float(forecast_values[0]) if forecast_values else None,
            "backtest_mape": getattr(model, "backtest_mape", None),
            "backtest_mae": getattr(model, "backtest_mae", None),
            "backtest_rmse": getattr(model, "backtest_rmse", None),
            "status": "success",
            "error_message": None,
            "model_selection_log": selection_log,
            "all_models_results": [
                {
                    "model_name": m.get("model_name", str(m)) if isinstance(m, dict) else getattr(m, "model_name", str(m)),
                    "backtest_mape": m.get("backtest_mape") if isinstance(m, dict) else getattr(m, "backtest_mape", None),
                    "backtest_mae": m.get("backtest_mae") if isinstance(m, dict) else getattr(m, "backtest_mae", None),
                    "backtest_rmse": m.get("backtest_rmse") if isinstance(m, dict) else getattr(m, "backtest_rmse", None),
                    "status": m.get("status", "unknown") if isinstance(m, dict) else getattr(m, "status", "unknown"),
                    "is_optimal": False,
                }
                for m in (all_models or [])
            ],
        }
        # 标记最优模型
        if model_detail["all_models_results"] and model_key:
            for item in model_detail["all_models_results"]:
                if item.get("model_name") == model.model_name:
                    item["is_optimal"] = True
                    break

        return TopDownBenchmarkResult(
            target_col=target_col,
            model=model,
            total_forecast=float(forecast_values[0]) if forecast_values else None,
            forecast_timeline=[float(v) for v in forecast_values] if forecast_values else [],
            status="success",
            model_detail=model_detail,
            backtest_mape=model_detail.get("backtest_mape"),
            backtest_mae=model_detail.get("backtest_mae"),
            backtest_rmse=model_detail.get("backtest_rmse"),
            all_models=all_models or [],
            model_selection_log=selection_log,
        )
    except Exception as exc:
        logger.warning("Top-Down benchmark modeling failed for %s: %s", target_col, exc)
        return TopDownBenchmarkResult(
            target_col=target_col,
            total_forecast=None,
            forecast_timeline=[],
            status="failed",
            error_message=str(exc),
        )


def _build_model_selection_log(model: Any, all_models: list, model_key: str, model_name: str) -> list[dict[str, Any]]:
    """构建模型选择日志（CV评估步骤）。"""
    log: list[dict[str, Any]] = []
    if all_models:
        for m in all_models:
            if isinstance(m, dict):
                log.append({
                    "step": "cv_evaluation",
                    "model": m.get("model_name", str(m)),
                    "cv_mape": m.get("cv_mape"),
                })
    log.append({
        "step": "selected",
        "model": model_name,
        "reason": f"CV MAPE 最优 (模型: {model_key})",
    })
    return log
