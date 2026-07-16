"""
预测模型：注册器驱动的模型选择与迭代预测。

所有模型实现位于 insight_models/ 目录下，通过 InsightRegistry 自动发现。
本文件负责：
  1. 公共工具函数（_safe_linear_fit / _build_feature_design 等）
  2. 模型选择核心逻辑（choose_candidate_models：并发回测 + choose_total_model：CV 评估/Bonferroni/退化检测）
  3. 迭代预测（iterative_forecast：逐步预测）
  4. 向后兼容桥接（build_model_recommendations 等 re-export）

新增模型只需在 insight_models/ 目录下创建文件，无需修改本文件。
"""

# ruff: noqa: I001
from __future__ import annotations

import logging
import math
from concurrent.futures import as_completed

# Windows 兼容：ProcessPoolExecutor → ThreadPoolExecutor
import platform as _platform

if _platform.system() == "Windows":
    from concurrent.futures import ThreadPoolExecutor as ProcessPoolExecutor
else:
    from concurrent.futures import ProcessPoolExecutor
from typing import Any

import numpy as np
import pandas as pd

from .constants import ModelResult  # noqa: F401
from .registry import insight_registry

# 从共享层 re-export，供 insight_models/ 子模块通过 `from ..models import` 使用
from ..analysis_engine.diagnostics import ljung_box_test as _ljung_box_test
from ..analysis_engine.features import (  # noqa: F401
    build_feature_design as _build_feature_design,
    make_next_feature_row as _make_next_feature_row,
    predict_with_coeffs as _predict_with_coeffs,
    safe_linear_fit as _safe_linear_fit,
)
from ..analysis_engine.metrics import calc_smape as _calc_smape

logger = logging.getLogger(__name__)


# ── 向后兼容桥接层 ─────────────────────────────────────────────────────────

# 跨调用记录最近一次失败过的模型 key，用于上层注入 failed_models 字段
_LAST_FAILED_MODELS: set[str] = set()


def get_last_failed_models() -> list[str]:
    """返回本次训练中 backtest 失败的模型 key 列表（线程不安全，调用方需在主流程中立即读取）。"""
    return sorted(_LAST_FAILED_MODELS)


def choose_candidate_models(
    monthly_df: pd.DataFrame, runtime_config: dict[str, Any], enabled_models: list[str] | None = None
) -> dict[str, ModelResult]:
    """通过注册器自动发现并并发执行所有可用模型的回测。

    重要行为变更（修复 #P0-ARIMA-cache）：
    - 之前 catch 后只 logger.warning(exc_info=True)，导致 ARIMA 族偶发异常被静默吞掉，
      用户看到「模型没训练、缓存里没结果」却找不到原因。
    - 现在改为 logger.exception（ERROR 级别 + 自动附带完整堆栈），让异常可观测。
    - 同时把"模型失败"状态记录到一个全局可见的失败集合（_LAST_FAILED_MODELS），
      上层可以在 result 里追加 failed_models 字段，前端 UI 可以直接展示。
    """
    global _LAST_FAILED_MODELS
    _LAST_FAILED_MODELS = set()
    target_col = runtime_config.get("target_col", "total_import")
    eligible_keys = insight_registry.get_eligible_models(monthly_df, target_col, runtime_config)
    if enabled_models is not None:
        eligible_keys = [k for k in eligible_keys if k in enabled_models]
    models: dict[str, ModelResult] = {}

    # 并发执行所有模型回测（模型间完全独立，无状态共享）
    logger.info(
        "choose_candidate_models: 开始回测 %d 个模型 (workers=%d)",
        len(eligible_keys),
        min(4, max(1, len(eligible_keys))),
    )
    with ProcessPoolExecutor(max_workers=min(4, max(1, len(eligible_keys)))) as executor:
        futures: dict[Any, str] = {}
        for key in eligible_keys:
            instance = insight_registry.build(key)
            futures[executor.submit(instance.backtest, monthly_df, target_col, runtime_config)] = key
        for i, future in enumerate(as_completed(futures), 1):
            key = futures[future]
            try:
                result = future.result()
                # 非负截断：forecast 字段强制 >=0（物理上进口量不可能为负）
                result.forecast = max(0.0, float(result.forecast))
                # predictions 序列也截断（防止前端图表展示负值）
                if result.predictions is not None and len(result.predictions) > 0:
                    result.predictions = result.predictions.clip(lower=0.0)
                models[key] = result
                logger.info("  [%d/%d] %s 回测完成", i, len(eligible_keys), key)
            except Exception as exc:
                # 升级为 ERROR 级别，便于排障；同时记录到全局失败集合
                _LAST_FAILED_MODELS.add(key)
                logger.exception(
                    "Insight model %s backtest failed (will be excluded from candidates): %s",
                    key,
                    exc,
                )
                # Add a failed ModelResult placeholder
                models[key] = ModelResult(
                    model_name=key,
                    forecast=0.0,
                    backtest_mape=np.nan,
                    backtest_mae=np.nan,
                    backtest_rmse=np.nan,
                    predictions=pd.Series(dtype=float),
                    residuals=pd.Series(dtype=float),
                    diagnostics={},
                    error_message=str(exc),
                    status="failed",
                )
    if _LAST_FAILED_MODELS:
        logger.warning(
            "Total %d/%d models failed during backtest: %s",
            len(_LAST_FAILED_MODELS),
            len(eligible_keys),
            sorted(_LAST_FAILED_MODELS),
        )
    return models


def build_model_recommendations(
    monthly_df: pd.DataFrame, candidates_map: dict[str, ModelResult], target_col: str = "total_import"
) -> list[dict[str, Any]]:
    total_series = monthly_df[target_col].dropna()
    recommendations: list[dict[str, Any]] = []
    if total_series.empty:
        return recommendations
    seasonal_period = 12 if len(total_series) >= 24 else max(3, min(6, len(total_series) // 2 or 1))
    seasonal_strength = (
        float(abs(total_series.autocorr(seasonal_period))) if len(total_series) > seasonal_period else 0.0
    )
    trend_strength = float(abs(total_series.diff().dropna().autocorr(1))) if len(total_series.dropna()) > 6 else 0.0
    arrive_coverage = 0.0
    if "arrive_actual" in monthly_df.columns:
        arrive_coverage = float(monthly_df["arrive_actual"].notna().mean())
    scored_rows: list[dict[str, Any]] = []
    for key, model in candidates_map.items():
        score = 0.0
        reasons: list[str] = []
        if not np.isnan(model.backtest_mape):
            score += max(0.0, 100.0 - float(model.backtest_mape) * 5.0)
            reasons.append(f"回测 MAPE {model.backtest_mape:.2f}%")
        if not np.isnan(model.backtest_rmse):
            score += max(0.0, 30.0 - math.log1p(float(model.backtest_rmse)))
        if model.diagnostics.get("white_noise_pass") == 1:
            score += 8.0
            reasons.append("残差更接近白噪声")
        if key == "seasonal_naive" and seasonal_strength >= 0.45:
            score += 10.0
            reasons.append("历史月度季节性较强")
        if key == "rolling_mean" and seasonal_strength < 0.35:
            score += 6.0
            reasons.append("近期波动更适合平滑估计")
        if key == "autoregressive" and trend_strength >= 0.2:
            score += 7.0
            reasons.append("自身节奏延续性较明显")
        if key == "seasonal_trend" and seasonal_strength >= 0.3:
            score += 11.0
            reasons.append("趋势与季节性可同时建模")
        if key == "feature_regression":
            score += 13.0
            reasons.append("已引入滞后、滚动和日历特征，适合复杂月度节奏")
        if key == "residual_corrected_regression":
            score += 14.0
            reasons.append("在特征工程回归基础上继续修正系统性偏差")
        if key == "arrive_regression" and arrive_coverage >= 0.7:
            score += 9.0
            reasons.append("到港链路覆盖较完整")
        if key == "hybrid_ensemble":
            score += 12.0
            reasons.append("融合多模型结果以降低单模型偏差")
        if key == "arima" and trend_strength >= 0.15:
            score += 10.0
            reasons.append("ARIMA 自动定阶适合捕捉趋势与自相关结构")
        if key == "sarima" and seasonal_strength >= 0.3:
            score += 13.0
            reasons.append("SARIMA 季节建模适合月度周期性较强的序列")
        if key == "arimax":
            # 仅在存在可用外生变量时加分，避免推荐无法运行的模型
            exog_available = any(
                col != target_col
                and not any(str(col).lower().startswith(p) for p in ("date", "month", "year"))
                and pd.api.types.is_numeric_dtype(monthly_df[col])
                for col in monthly_df.columns
            )
            if exog_available:
                score += 11.0
                reasons.append("ARIMAX 利用外生变量增强短期预测精度")
        if key == "sarimax" and seasonal_strength >= 0.25:
            score += 14.0
            reasons.append("SARIMAX 同时捕捉季节性结构与外生变量影响")
        scored_rows.append(
            {
                "value": key,
                "label": insight_registry.get_name_map().get(key, key),
                "reason": "；".join(reasons[:2]) or "适合作为当前数据条件下的候选模型",
                "priority": int(round(score)),
            }
        )
    scored_rows.sort(key=lambda item: item["priority"], reverse=True)
    return scored_rows


def choose_total_model(
    monthly_df: pd.DataFrame,
    model_mode: str,
    runtime_config: dict[str, Any],
    model_params: dict[str, Any] | None = None,
    enabled_models: list[str] | None = None,
) -> tuple[ModelResult, list[ModelResult], list[dict[str, Any]], str | None]:
    target_col = runtime_config.get("target_col", "total_import")
    # 将 model_params 合并到 runtime_config 中，供模型实例使用
    if model_params:
        augmented_config = {**runtime_config, "model_params": model_params}
    else:
        augmented_config = runtime_config
    candidates_map = choose_candidate_models(monthly_df, augmented_config, enabled_models)
    # 如果启用模型过滤后没有候选，回退到运行所有模型（避免空集崩溃）
    if not candidates_map and enabled_models is not None:
        logger.warning("enabled_models=%s 过滤后无候选模型，已自动回退到全量模型", enabled_models)
        candidates_map = choose_candidate_models(monthly_df, augmented_config, enabled_models=None)
    candidates = list(candidates_map.values())
    if not candidates:
        raise ValueError("当前数据条件下没有可用的预测模型，请检查数据完整性")
    recommendations = build_model_recommendations(monthly_df, candidates_map, target_col)
    recommended_model_mode = recommendations[0]["value"] if recommendations else None
    name_map = insight_registry.get_name_map()  # noqa: F841

    def _rolling_cv_evaluate(
        model_key: str,
        n_splits: int = 3,
    ) -> float:
        """
        对单个模型做 expanding window 滚动 CV，返回加权 MAPE。

        权重：最近 3 期 [0.5, 0.3, 0.2]，越近期权重越高。
        CV 失败时回退到该模型的 hold-out backtest_mape。
        """
        try:
            instance = insight_registry.build(model_key)
        except Exception:
            return float(candidates_map[model_key].backtest_mape)

        target_col = augmented_config.get("target_col", "total_import")
        min_train = max(int(augmented_config.get("min_train_size") or 18), 18)
        total_len = len(monthly_df)
        step = max(3, (total_len - min_train) // n_splits)

        cv_mapes: list[float] = []
        for split_i in range(n_splits):
            train_end = min_train + split_i * step
            test_end = min(train_end + step, total_len)
            if train_end >= total_len or test_end <= train_end:
                continue
            train_df = monthly_df.iloc[:train_end].copy()
            test_actual = monthly_df[target_col].iloc[train_end:test_end].dropna()
            if test_actual.empty:
                continue
            try:
                # CV 内部不裁剪 history_window（train_df 已是子集）
                cv_config = {k: v for k, v in augmented_config.items() if k != "history_window"}
                result = instance.backtest(train_df, target_col, cv_config)
                # 用最后一步预测值与实际值比较
                pred_val = result.forecast
                actual_val = float(test_actual.iloc[0])
                if actual_val != 0:
                    cv_mapes.append(abs(actual_val - pred_val) / abs(actual_val) * 100)
            except Exception:
                continue

        if not cv_mapes:
            return float(candidates_map[model_key].backtest_mape)

        # 加权平均：近期权重高
        weights = [0.5, 0.3, 0.2][: len(cv_mapes)]
        total_w = sum(weights)
        return sum(w * m for w, m in zip(weights, cv_mapes, strict=False)) / total_w

    def _auto_pick() -> ModelResult:
        """对所有 eligible 模型做滚动 CV，选 CV MAPE 最低者。

        质量关卡：
        P0: MAPE > 25% → 标记 degraded=True
        P1: Bonferroni 校正 → 模型数 N≥5 时放大 gap 阈值，避免多重比较假阳性
        P2: SMAPE > 25% → MAPE 在近零值爆炸时的辅助验证
        P3: Ljung-Box p < 0.05 → 残差有结构，CI 可能不可靠
        """
        valid = [m for m in candidates if not np.isnan(m.backtest_mape)]
        if not valid:
            return candidates[0]

        reverse_map = {v: k for k, v in insight_registry.get_name_map().items()}

        # 对所有 valid 候选跑滚动 CV（最多 ~12 个，可接受）
        cv_results: list[tuple[ModelResult, float]] = []
        for m in valid:
            key = reverse_map.get(m.model_name)
            if not key:
                continue
            cv_mape = _rolling_cv_evaluate(key)
            cv_results.append((m, cv_mape))

        if not cv_results:
            return valid[0]

        n_models = len(cv_results)

        # 按 CV MAPE 排序
        cv_results.sort(key=lambda x: x[1])
        best_model, best_cv_mape = cv_results[0]

        # 记录 CV MAPE 到 diagnostics
        if not np.isnan(best_model.backtest_mape):
            best_model.diagnostics["cv_mape"] = best_cv_mape

        # ── P0: CV MAPE > 25% 标记退化（CV MAPE 比 backtest MAPE 更诚实，避免 in-sample 乐观）──
        MAPE_DEGRADED_THRESHOLD = 25.0
        if not np.isnan(best_cv_mape) and best_cv_mape > MAPE_DEGRADED_THRESHOLD:
            best_model.degraded = True

        # ── P2: SMAPE 辅助验证（MAPE 在近零值上会爆炸，SMAPE 范围 [0,200] 更稳健）──
        SMAPE_DEGRADED_THRESHOLD = 25.0
        try:
            if (
                hasattr(best_model, "residuals")
                and best_model.residuals is not None
                and hasattr(best_model, "predictions")
                and best_model.predictions is not None
            ):
                _res = best_model.residuals.dropna().astype(float)
                _pred = best_model.predictions.dropna().astype(float)
                if len(_res) >= 2 and len(_pred) >= 2:
                    _common_idx = _res.index.intersection(_pred.index)
                    if len(_common_idx) >= 2:
                        _actual = _pred.loc[_common_idx] + _res.loc[_common_idx]
                        best_smape = _calc_smape(_actual, _pred.loc[_common_idx])
                        best_model.diagnostics["cv_smape"] = float(best_smape)
                        if best_smape > SMAPE_DEGRADED_THRESHOLD:
                            best_model.degraded = True
                            best_model.diagnostics["_smape_warn"] = (
                                f"SMAPE={best_smape:.1f}% > {SMAPE_DEGRADED_THRESHOLD}%，MAPE可能因近零值被低估"
                            )
        except Exception:
            pass  # SMAPE 非致命

        # ── P3: Ljung-Box 残差检验（p<0.05 → 残差有结构，预测区间不可靠）──
        try:
            if hasattr(best_model, "residuals") and best_model.residuals is not None:
                _res = best_model.residuals.dropna().astype(float)
                if len(_res) >= 6:
                    _lb = _ljung_box_test(_res, lags=min(4, len(_res) // 4))
                    _lb_pvalue = _lb.get("lb_pvalue", 1.0) if isinstance(_lb, dict) else 1.0
                    best_model.diagnostics["ljung_box_pvalue"] = (
                        float(_lb_pvalue) if not np.isnan(float(_lb_pvalue)) else None
                    )
                    if _lb_pvalue < 0.05:
                        best_model.degraded = True
                        best_model.diagnostics["_lb_warn"] = (
                            f"Ljung-Box p={_lb_pvalue:.4f} < 0.05，残差存在自相关结构，预测置信区间可能偏窄"
                        )
        except Exception:
            pass  # Ljung-Box 非致命

        # ── P1: Bonferroni 多重比较校正 ──
        # 基础 gap 阈值 1.0%（MAPE 百分点），按参与比较的模型数 N 做 log10(N) 缩放
        BASE_GAP_THRESHOLD = 1.0
        _bonferroni_factor = max(1.0, math.log10(max(n_models, 1)))
        MAPE_GAP_THRESHOLD = BASE_GAP_THRESHOLD * _bonferroni_factor
        best_model.diagnostics["bonferroni_n_models"] = n_models
        best_model.diagnostics["bonferroni_gap_threshold"] = round(MAPE_GAP_THRESHOLD, 2)
        if len(cv_results) >= 2:
            runner_up_mape = cv_results[1][1]
            gap = runner_up_mape - best_cv_mape
            if gap < MAPE_GAP_THRESHOLD:
                best_model.close_runner_up = cv_results[1][0].model_name
                best_model.cv_mape_gap = round(gap, 2)
                if n_models >= 5:
                    best_model.diagnostics["_bonferroni_warn"] = (
                        f"最优MAPE={best_cv_mape:.2f}% vs 次优={runner_up_mape:.2f}%，"
                        f"gap={gap:.2f}% < Bonferroni阈值={MAPE_GAP_THRESHOLD:.2f}% "
                        f"(N={n_models})，无法排除随机优势"
                    )

        return best_model

    if model_mode == "auto":
        selected = _auto_pick()
    elif model_mode == "recommended":
        if recommended_model_mode and recommended_model_mode in candidates_map:
            selected = candidates_map[recommended_model_mode]
        else:
            logger.warning("推荐模型 %s 不可用，降级为 auto", recommended_model_mode)
            selected = _auto_pick()
    else:
        # 用户手动指定了具体模型
        if model_mode in candidates_map:
            selected = candidates_map[model_mode]
        else:
            # 检查 model_mode 是否是已知的注册模型：未知模型名应直接报错
            known_model_keys = set(insight_registry.get_name_map().keys())
            if model_mode not in known_model_keys:
                raise ValueError(f"未知的模型标识：{model_mode!r}，可用模型：{sorted(known_model_keys)}")
            logger.warning("手动模型 %s 不可用，降级为 auto", model_mode)
            selected = _auto_pick()
    return selected, candidates, recommendations, recommended_model_mode


def _iterative_forecast_v1(
    monthly_df: pd.DataFrame, model: ModelResult, horizon: int, runtime_config: dict[str, Any]
) -> list[float]:
    """原有迭代预测逻辑（回退路径），通过注册器的 forecast_step 逐步预测。"""
    target_col = runtime_config.get("target_col", "total_import")
    values = monthly_df[target_col].dropna().tolist()
    outputs: list[float] = []

    def _clamp(v: float) -> float:
        return max(0.0, float(v))

    name_map = insight_registry.get_name_map()
    reverse_map = {v: k for k, v in name_map.items()}
    model_key = reverse_map.get(model.model_name)

    if model_key:
        try:
            instance = insight_registry.build(model_key)
            for _ in range(horizon):
                forecast = instance.forecast_step(values, model, runtime_config, monthly_df)
                outputs.append(_clamp(float(forecast)))
                values.append(_clamp(float(forecast)))
            return outputs
        except Exception as e:
            logging.getLogger(__name__).warning(f"注册器模型 {model_key} 迭代预测失败，回退到简单递推：{e}")

    # Fallback: 简单递推（不依赖注册器）
    for _ in range(horizon):
        outputs.append(_clamp(values[-1]))
        values.append(_clamp(values[-1]))
    return outputs


def iterative_forecast(
    monthly_df: pd.DataFrame, model: ModelResult, horizon: int, runtime_config: dict[str, Any]
) -> list[float]:
    """三分类迭代预测（v2）：根据模型 category 选择最优外推策略。

    | 类型 | category | 策略 |
    |------|----------|------|
    | A: 一次性外推 | arima, bridge | fit 仅用真实历史值一次 → forecast(steps=horizon) |
    | B: 递归预测   | ml, feature_regression, seasonal_regression, residual_regression, autoregressive | train 仅用真实历史值一次 → 每步 predict 递推（不 retrain） |
    | C: 无状态     | seasonal_baseline, moving_average, ensemble, regression 等 | 保持原有逐步递归逻辑 |

    回退开关：runtime_config["iterative_forecast_v2"] = False 走 v1 路径。
    """
    if not runtime_config:
        runtime_config = {}

    # 回退开关
    use_v2 = runtime_config.get("iterative_forecast_v2", True)
    if not use_v2:
        return _iterative_forecast_v1(monthly_df, model, horizon, runtime_config)

    target_col = runtime_config.get("target_col", "total_import")
    model_name = model.model_name

    # 获取模型 key（从 label 反向查找）
    name_map = insight_registry.get_name_map()
    reverse_map = {v: k for k, v in name_map.items()}
    model_key = reverse_map.get(model_name)

    if not model_key:
        return _iterative_forecast_v1(monthly_df, model, horizon, runtime_config)

    # 获取模型实例和 category
    try:
        instance = insight_registry.build(model_key)
        category = getattr(instance, "category", "")
    except Exception:
        return _iterative_forecast_v1(monthly_df, model, horizon, runtime_config)

    # 真实历史值（不含预测值）
    original_values = monthly_df[target_col].dropna().tolist()

    def _clamp_nonneg(v: float) -> float:
        return max(0.0, float(v))

    try:
        if category in ("arima", "bridge"):
            # === A 类：一次性外推 ===
            forecasts = instance.forecast_direct(original_values, model, runtime_config, monthly_df, horizon)
            return [_clamp_nonneg(v) for v in forecasts]

        elif category in ("ml", "feature_regression", "seasonal_regression", "residual_regression", "autoregressive"):
            # === B 类：递归预测但不 retrain ===
            trained = instance.train_once(original_values, model, runtime_config, monthly_df)
            values = list(original_values)
            outputs: list[float] = []
            for _ in range(horizon):
                pred = instance.predict_step(values, model, runtime_config, monthly_df, trained)
                pred = _clamp_nonneg(pred)
                outputs.append(pred)
                values.append(pred)
            return outputs

        else:
            # === C 类：保持原有逐步递归逻辑 ===
            values = list(original_values)
            outputs: list[float] = []
            for _ in range(horizon):
                forecast = instance.forecast_step(values, model, runtime_config, monthly_df)
                forecast = _clamp_nonneg(forecast)
                outputs.append(float(forecast))
                values.append(float(forecast))
            return outputs

    except Exception as e:
        logger.warning(
            "iterative_forecast v2 模型 %s (category=%s) 失败，回退到 v1：%s",
            model_key,
            category,
            e,
        )
        return _iterative_forecast_v1(monthly_df, model, horizon, runtime_config)
