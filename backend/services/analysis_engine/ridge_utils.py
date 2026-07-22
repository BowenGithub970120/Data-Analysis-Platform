"""
analysis_engine.ridge_utils — Ridge 回归 with StandardScaler + TimeSeriesSplit CV

替代 OLS 最小二乘，通过 TimeSeriesSplit CV 在 logspace(-3, 2, 10) 中选 alpha。
对外暴露 ridge_fit / ridge_predict，签名与 safe_linear_fit / predict_with_coeffs 兼容。
"""

from __future__ import annotations

import logging

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.model_selection import TimeSeriesSplit, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

logger = logging.getLogger(__name__)

# ── 共享常量 ────────────────────────────────────────────────────────────────────
RIDGE_ALPHAS: np.ndarray = np.logspace(-3, 2, 10)
CV_N_SPLITS: int = 5
MIN_CV_SAMPLES: int = 12
RIDGE_FALLBACK_ALPHA: float = 1.0


def ridge_fit(
    x: np.ndarray,
    y: np.ndarray,
    alphas: np.ndarray | None = None,
    n_splits: int = CV_N_SPLITS,
    min_samples: int = MIN_CV_SAMPLES,
    fallback_alpha: float = RIDGE_FALLBACK_ALPHA,
) -> tuple[np.ndarray, float, float]:
    """
    Ridge 回归拟合，通过 TimeSeriesSplit CV 选择 alpha。

    Pipeline:
        1. StandardScaler → 2. Ridge(alpha)
        3. TimeSeriesSplit(n_splits) → neg_mean_squared_error → 选最佳 alpha
        4. 全量数据拟合返回系数

    Args:
        x: 特征矩阵 (n_samples, n_features)
        y: 目标向量 (n_samples,)
        alphas: 候选 alpha 列表，默认 logspace(-3, 2, 10)
        n_splits: TimeSeriesSplit 折数
        min_samples: 最小样本量，不足时回退到固定 fallback_alpha
        fallback_alpha: 样本不足或 CV 全部失败时的回退 alpha

    Returns:
        (coeffs, best_alpha, cv_score)
        coeffs: [intercept, coef_1, coef_2, ...] — 与 safe_linear_fit 输出格式一致
        best_alpha: 最优正则化强度
        cv_score: 最优 alpha 对应的 CV 平均 neg_mse（越大越好）
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)

    if x.ndim == 1:
        x = x.reshape(-1, 1)

    n_samples = len(x)

    # ── 样本不足 → 直接使用 fallback alpha ──────────────────────────────────
    if n_samples < min_samples or n_samples < 5:
        alpha = fallback_alpha
        pipe = Pipeline(
            [
                ("scaler", StandardScaler()),
                ("ridge", Ridge(alpha=alpha, fit_intercept=True)),
            ]
        )
        pipe.fit(x, y)
        ridge_model: Ridge = pipe.named_steps["ridge"]
        intercept = float(ridge_model.intercept_)
        coeffs = np.r_[intercept, ridge_model.coef_]
        logger.debug("ridge_fit: sample=%d < min=%d, using fallback alpha=%.4f", n_samples, min_samples, alpha)
        return coeffs, alpha, np.nan

    # ── CV 选 alpha ────────────────────────────────────────────────────────
    alpha_candidates = np.asarray(alphas, dtype=float) if alphas is not None else RIDGE_ALPHAS

    best_alpha = fallback_alpha
    best_score = -np.inf

    actual_splits = min(n_splits, max(2, n_samples // 3))

    for alpha in alpha_candidates:
        pipe = Pipeline(
            [
                ("scaler", StandardScaler()),
                ("ridge", Ridge(alpha=float(alpha), fit_intercept=True)),
            ]
        )
        try:
            tscv = TimeSeriesSplit(n_splits=actual_splits)
            scores = cross_val_score(pipe, x, y, cv=tscv, scoring="neg_mean_squared_error")
            score = float(np.mean(scores))
        except Exception as e:# CV 失败 → fit + in-sample neg_mse
            logger.exception("Unexpected error in ridge_utils")

            try:
                pipe.fit(x, y)
                pred = pipe.predict(x)
                mse = float(np.mean((y - pred) ** 2))
                score = -mse
            except Exception as e:
                logger.exception("Unexpected error in ridge_utils")

                score = -np.inf

        if not np.isnan(score) and score > best_score:
            best_score = score
            best_alpha = float(alpha)

    # ── 全量拟合 + 系数反变换（scaler → raw）────────────────────────────────
    pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("ridge", Ridge(alpha=best_alpha, fit_intercept=True)),
        ]
    )
    pipe.fit(x, y)

    scaler: StandardScaler = pipe.named_steps["scaler"]
    ridge_model: Ridge = pipe.named_steps["ridge"]

    scaled_intercept = float(ridge_model.intercept_)
    scaled_coefs = ridge_model.coef_  # shape (n_features,)

    # 反变换：将 scaled 空间的系数映射回原始特征空间
    # scaled_x = (raw_x - mean) / std
    # y = scaled_intercept + sum(scaled_coef_j * scaled_x_j)
    #   = scaled_intercept + sum(scaled_coef_j * (raw_x_j - mean_j) / std_j)
    #   = (scaled_intercept - sum(scaled_coef_j * mean_j / std_j)) + sum((scaled_coef_j / std_j) * raw_x_j)
    mean = scaler.mean_
    std = scaler.scale_
    # 处理 std=0 的退化特征（常数列）
    safe_std = np.where(std > 1e-10, std, 1.0)

    raw_coefs = scaled_coefs / safe_std
    raw_intercept = scaled_intercept - float(np.sum(scaled_coefs * mean / safe_std))
    coeffs = np.r_[raw_intercept, raw_coefs]

    logger.debug(
        "ridge_fit: best_alpha=%.4f, cv_score=%.4f, n_features=%d, n_samples=%d",
        best_alpha,
        best_score,
        x.shape[1],
        n_samples,
    )
    return coeffs, best_alpha, float(best_score)


def ridge_predict(coeffs: np.ndarray, x: np.ndarray) -> np.ndarray:
    """
    用 Ridge 系数做预测。

    Args:
        coeffs: [intercept, coef_1, coef_2, ...]
        x: (n_samples, n_features) 或单样本 (n_features,)

    Returns:
        预测值数组，shape 与 sample 数匹配
    """
    x = np.asarray(x, dtype=float)
    if x.ndim == 1:
        x = x.reshape(1, -1)
    return coeffs[0] + x @ coeffs[1:]
