"""
analysis_engine.cv_order — ARIMA 阶数选择的 Rolling TS CV

替代 AIC 定阶，使用 Rolling/Expanding TimeSeries CV 评估候选阶数的预测误差。
候选阶数生成逻辑仍由各模型自行负责，本模块只做：给定候选阶数列表 → 选最优。
"""

from __future__ import annotations

import logging
import warnings

import numpy as np
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.statespace.sarimax import SARIMAX

logger = logging.getLogger(__name__)

# ── 共享常量 ────────────────────────────────────────────────────────────────────
CV_N_SPLITS: int = 5
CV_MIN_TRAIN_RATIO: float = 0.5
CV_FALLBACK_ORDER: tuple[int, int, int] = (1, 0, 0)

# 对于 SARIMA，加上季节阶数
CV_FALLBACK_SEASONAL_ORDER: tuple[int, int, int, int] = (0, 0, 0, 12)


def cv_select_arima_order(
    series: np.ndarray,
    candidate_orders: list[tuple[int, int, int]],
    n_splits: int = CV_N_SPLITS,
    min_train_ratio: float = CV_MIN_TRAIN_RATIO,
    fallback_order: tuple[int, int, int] = CV_FALLBACK_ORDER,
) -> tuple[int, int, int]:
    """
    Rolling TS CV 选择最优 ARIMA(p,d,q) 阶数。

    对每个候选阶数，将序列切分为 n_splits 个时间窗，用 train 拟合 test 预测，
    计算平均 RMSE，选 RMSE 最小的阶数。

    Args:
        series: 时间序列 (n,)
        candidate_orders: 候选阶数列表 [(p,d,q), ...]
        n_splits: Rolling 窗口数
        min_train_ratio: 每折最小训练数据占比
        fallback_order: 候选列表为空或全部失败时的回退阶数

    Returns:
        (p, d, q) 最优阶数
    """
    # 防御：确保 series 是 1-D 数组（pandas .values 在单行时可能返回 0-d）
    series = np.asarray(series, dtype=float).ravel()

    n = len(series)

    if n < 10 or len(candidate_orders) == 0:
        logger.warning(
            "cv_select_arima_order: n=%d, candidates=%d → fallback %s",
            n,
            len(candidate_orders),
            fallback_order,
        )
        return fallback_order

    min_train = max(int(n * min_train_ratio), 8)
    best_order = fallback_order
    best_rmse = np.inf

    for order in candidate_orders:
        p, d, q = order
        if p + d + q > n // 3:
            continue

        rmses: list[float] = []
        test_size = max(1, (n - min_train) // n_splits)

        for split_i in range(n_splits):
            train_end = n - test_size * (n_splits - split_i)
            if train_end <= min_train:
                continue

            train_series = series[:train_end]
            # 防御：空序列直接跳过
            if len(train_series) == 0:
                continue
            train_series = np.asarray(train_series, dtype=float).ravel()
            test_series = series[train_end : train_end + test_size]

            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    model = ARIMA(train_series, order=order)
                    fitted = model.fit(method_kwargs={"maxiter": 500})
                forecast = fitted.forecast(steps=len(test_series))
                rmse = float(np.sqrt(np.mean((test_series - forecast) ** 2)))
                if not np.isnan(rmse) and not np.isinf(rmse):
                    rmses.append(rmse)
            except Exception as e:
                logger.warning("cv_order ARIMA fit failed: %s", e)

                continue

        if rmses:
            avg_rmse = float(np.mean(rmses))
            if avg_rmse < best_rmse:
                best_rmse = avg_rmse
                best_order = order

    logger.debug(
        "cv_select_arima_order: best=%s, rmse=%.4f, n_candidates=%d, n=%d",
        best_order,
        best_rmse,
        len(candidate_orders),
        n,
    )
    return best_order


def cv_select_sarima_order(
    series: np.ndarray,
    candidate_orders: list[tuple[tuple[int, int, int], tuple[int, int, int, int]]],
    n_splits: int = CV_N_SPLITS,
    min_train_ratio: float = CV_MIN_TRAIN_RATIO,
    fallback_order: tuple[tuple[int, int, int], tuple[int, int, int, int]] | None = None,
) -> tuple[tuple[int, int, int], tuple[int, int, int, int]]:
    """
    Rolling TS CV 选择最优 SARIMA (order, seasonal_order) 组合。

    Args:
        series: 时间序列 (n,)
        candidate_orders: 候选阶数列表 [((p,d,q), (P,D,Q,s)), ...]
        n_splits: Rolling 窗口数
        min_train_ratio: 每折最小训练数据占比
        fallback_order: 回退阶数，默认 ((1,0,0), (0,0,0,12))

    Returns:
        ((p,d,q), (P,D,Q,s)) 最优阶数
    """

    if fallback_order is None:
        fallback_order = ((1, 0, 0), CV_FALLBACK_SEASONAL_ORDER)

    # 防御：确保 series 是 1-D 数组（pandas .values 在单行时可能返回 0-d）
    series = np.asarray(series, dtype=float).ravel()
    if series.ndim != 1:
        logger.warning("cv_select_sarima_order: series.ndim=%d → fallback", series.ndim)
        return fallback_order

    n = len(series)

    if n < 12 or len(candidate_orders) == 0:
        logger.warning(
            "cv_select_sarima_order: n=%d, candidates=%d → fallback %s",
            n,
            len(candidate_orders),
            fallback_order,
        )
        return fallback_order

    min_train = max(int(n * min_train_ratio), 12)
    best_order = fallback_order
    best_rmse = np.inf

    for order, seasonal_order in candidate_orders:
        p, d, q = order
        P, D, Q, s = seasonal_order
        if (p + q + P + Q + d + D) > n // 3:
            continue

        rmses: list[float] = []
        test_size = max(1, (n - min_train) // n_splits)

        for split_i in range(n_splits):
            train_end = n - test_size * (n_splits - split_i)
            if train_end <= min_train:
                continue

            train_series = series[:train_end]
            # 防御：空序列或0-d数组直接跳过
            if len(train_series) == 0:
                continue
            train_series = np.asarray(train_series, dtype=float).ravel()
            test_series = series[train_end : train_end + test_size]

            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    model = SARIMAX(
                        train_series,
                        order=order,
                        seasonal_order=seasonal_order,
                        enforce_stationarity=False,
                        enforce_invertibility=False,
                    )
                    fitted = model.fit(disp=False, maxiter=200)
                forecast = fitted.forecast(steps=len(test_series))
                rmse = float(np.sqrt(np.mean((test_series - forecast) ** 2)))
                if not np.isnan(rmse) and not np.isinf(rmse):
                    rmses.append(rmse)
            except Exception as e:
                logger.warning("cv_order SARIMA fit failed: %s", e)

                continue

        if rmses:
            avg_rmse = float(np.mean(rmses))
            if avg_rmse < best_rmse:
                best_rmse = avg_rmse
                best_order = (order, seasonal_order)

    logger.debug(
        "cv_select_sarima_order: best=%s, rmse=%.4f, n_candidates=%d, n=%d",
        best_order,
        best_rmse,
        len(candidate_orders),
        n,
    )
    return best_order


def cv_select_sarimax_order(
    series: np.ndarray,
    exog: np.ndarray | None,
    candidate_orders: list[tuple[tuple[int, int, int], tuple[int, int, int, int]]],
    n_splits: int = CV_N_SPLITS,
    min_train_ratio: float = CV_MIN_TRAIN_RATIO,
    fallback_order: tuple[tuple[int, int, int], tuple[int, int, int, int]] | None = None,
) -> tuple[tuple[int, int, int], tuple[int, int, int, int]]:
    """
    Rolling TS CV 选择最优 SARIMAX (order, seasonal_order)，含外生变量。

    与 cv_select_sarima_order 相同，但拟合时传入外生变量 exog。
    """
    if fallback_order is None:
        fallback_order = ((1, 0, 0), CV_FALLBACK_SEASONAL_ORDER)

    # 防御：确保 series 是 1-D 数组（pandas .values 在单行时可能返回 0-d）
    series = np.asarray(series, dtype=float).ravel()
    if series.ndim != 1:
        logger.warning("cv_select_sarima_order: series.ndim=%d → fallback", series.ndim)
        return fallback_order

    n = len(series)

    if n < 12 or len(candidate_orders) == 0:
        logger.warning(
            "cv_select_sarimax_order: n=%d, candidates=%d → fallback %s",
            n,
            len(candidate_orders),
            fallback_order,
        )
        return fallback_order

    min_train = max(int(n * min_train_ratio), 12)
    best_order = fallback_order
    best_rmse = np.inf

    for order, seasonal_order in candidate_orders:
        p, d, q = order
        P, D, Q, s = seasonal_order
        if (p + q + P + Q + d + D) > n // 3:
            continue

        rmses: list[float] = []
        test_size = max(1, (n - min_train) // n_splits)

        for split_i in range(n_splits):
            train_end = n - test_size * (n_splits - split_i)
            if train_end <= min_train:
                continue

            train_series = series[:train_end]
            # 防御：空序列或0-d数组直接跳过
            if len(train_series) == 0:
                continue
            train_series = np.asarray(train_series, dtype=float).ravel()
            test_series = series[train_end : train_end + test_size]
            train_exog = exog[:train_end] if exog is not None else None
            test_exog = exog[train_end : train_end + test_size] if exog is not None else None

            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    model = SARIMAX(
                        train_series,
                        exog=train_exog,
                        order=order,
                        seasonal_order=seasonal_order,
                        enforce_stationarity=False,
                        enforce_invertibility=False,
                    )
                    fitted = model.fit(disp=False, maxiter=200)
                forecast = fitted.forecast(steps=len(test_series), exog=test_exog)
                rmse = float(np.sqrt(np.mean((test_series - forecast) ** 2)))
                if not np.isnan(rmse) and not np.isinf(rmse):
                    rmses.append(rmse)
            except Exception as e:
                logger.warning("cv_order SARIMAX fit failed: %s", e)

                continue

        if rmses:
            avg_rmse = float(np.mean(rmses))
            if avg_rmse < best_rmse:
                best_rmse = avg_rmse
                best_order = (order, seasonal_order)

    logger.debug(
        "cv_select_sarimax_order: best=%s, rmse=%.4f, n_candidates=%d, n=%d",
        best_order,
        best_rmse,
        len(candidate_orders),
        n,
    )
    return best_order
