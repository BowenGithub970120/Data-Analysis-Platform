"""
因子服务 — 因子组合模型（适合性检验 / 载荷矩阵 / 综合评分）
==========================================================
从 factor_service.py 提取的 run_suitability_check / run_factor_loadings / run_factor_score。
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

from backend.src.apps.strategies.infrastructure.factor.engine_adapter import get_factor_engine_and_api
from backend.src.apps.strategies.infrastructure.factor.utils import safe_float

logger = logging.getLogger(__name__)


def run_suitability_check(
    symbols: list[str],
    factor_name: str,
    period: str,
    count: int,
    source: str | None = "akshare",
) -> dict[str, Any]:
    """Bartlett 球形检验 + KMO 取样充分性检验。"""
    factor_engine, api = get_factor_engine_and_api(source)

    factor_matrix: dict[str, pd.Series] = {}
    for sym in symbols:
        try:
            df = api.get_kline(sym, period=period, count=count)
            if df is None or df.empty:
                continue
            fac_series = factor_engine.calculate(df, factor_name)
            if fac_series is not None and not fac_series.empty:
                factor_matrix[sym] = fac_series.dropna()
        except Exception as e:
            logger.debug("[Suitability] 标的 %s 获取失败: %s", sym, e)

    if len(factor_matrix) < 3:
        raise ValueError(f"有效标的不足 3 个（实际 {len(factor_matrix)}），无法进行适合性检验")

    combined = pd.DataFrame(factor_matrix).dropna()
    if combined.shape[0] < 10 or combined.shape[1] < 3:
        raise ValueError("对齐后数据量不足（行<10 或 列<3），无法进行检验")

    X = combined.values

    # Bartlett
    try:
        from scipy import stats

        n_obs, n_vars = X.shape
        X_std = (X - X.mean(axis=0)) / (X.std(axis=0) + 1e-8)
        corr_matrix = np.corrcoef(X_std.T)
        det_val = np.linalg.det(corr_matrix)
        det_val = max(det_val, 1e-300)
        chi2_stat = -(n_obs - 1 - (2 * n_vars + 5) / 6) * np.log(det_val)
        df_val = n_vars * (n_vars - 1) / 2
        bartlett_p = float(1 - stats.chi2.cdf(chi2_stat, df=df_val))
    except Exception as e:
        logger.warning("[Suitability] Bartlett 检验失败: %s", e)
        bartlett_p = None

    # KMO
    try:
        X_std = (X - X.mean(axis=0)) / (X.std(axis=0) + 1e-8)
        corr_matrix = np.corrcoef(X_std.T)
        inv_corr = np.linalg.pinv(corr_matrix)
        diag_inv = np.sqrt(np.diag(inv_corr))
        partial_corr = -inv_corr / np.outer(diag_inv, diag_inv)
        np.fill_diagonal(partial_corr, 0)
        np.fill_diagonal(corr_matrix, 0)
        sum_corr_sq = float(np.sum(corr_matrix**2))
        sum_partial_sq = float(np.sum(partial_corr**2))
        kmo = sum_corr_sq / (sum_corr_sq + sum_partial_sq) if (sum_corr_sq + sum_partial_sq) > 0 else 0.0
    except Exception as e:
        logger.warning("[Suitability] KMO 检验失败: %s", e)
        kmo = None

    return {
        "bartlett_p": safe_float(bartlett_p),
        "kmo": safe_float(kmo),
        "n_assets": int(combined.shape[1]),
        "n_observations": int(combined.shape[0]),
        "suitable": (bartlett_p is not None and bartlett_p < 0.05) and (kmo is not None and kmo >= 0.6),
    }


def run_factor_loadings(
    symbols: list[str],
    factor_name: str,
    period: str,
    count: int,
    extract_method: str = "pca",
    rotation: str = "varimax",
    source: str | None = "akshare",
) -> dict[str, Any]:
    """计算因子载荷矩阵（PCA 或 EFA）。"""
    factor_engine, api = get_factor_engine_and_api(source)

    factor_matrix: dict[str, pd.Series] = {}
    for sym in symbols:
        try:
            df = api.get_kline(sym, period=period, count=count)
            if df is None or df.empty:
                continue
            fac_series = factor_engine.calculate(df, factor_name)
            if fac_series is not None and not fac_series.empty:
                factor_matrix[sym] = fac_series.dropna()
        except Exception as e:
            logger.debug("[Loadings] 标的 %s 获取失败: %s", sym, e)

    if len(factor_matrix) < 2:
        raise ValueError(f"有效标的不足 2 个（实际 {len(factor_matrix)}），无法计算载荷矩阵")

    combined = pd.DataFrame(factor_matrix).dropna()
    if combined.empty:
        raise ValueError("对齐后数据为空")

    X = combined.values
    valid_symbols = list(combined.columns)

    from sklearn.preprocessing import StandardScaler

    X_scaled = StandardScaler().fit_transform(X)

    if extract_method == "pca":
        from sklearn.decomposition import PCA

        n_max = min(X_scaled.shape[0], X_scaled.shape[1]) - 1
        pca_full = PCA(n_components=n_max)
        pca_full.fit(X_scaled)
        n_components = max(1, int(np.sum(pca_full.explained_variance_ > 1)))
        pca = PCA(n_components=n_components)
        pca.fit_transform(X_scaled)  # noqa: F841
        loadings = pca.components_.T.tolist()
        ev = pca.explained_variance_ratio_.tolist()
        cum_ev = float(np.sum(pca.explained_variance_ratio_))
    else:
        try:
            from factor_analyzer import FactorAnalyzer

            n_factors = max(1, min(len(valid_symbols) - 1, 5))
            fa = FactorAnalyzer(n_factors=n_factors, rotation=rotation if rotation != "none" else None)
            fa.fit(X_scaled)
            loadings = fa.loadings_.tolist()
            ev_raw, _ = fa.get_eigenvalues()
            n_components = len(loadings[0]) if loadings else 1
            ev_total = sum(abs(v) for v in ev_raw[:n_components]) or 1.0
            ev = [abs(v) / ev_total for v in ev_raw[:n_components]]
            cum_ev = float(sum(ev))
        except ImportError:
            logger.warning("[Loadings] factor_analyzer 未安装，降级为 PCA")
            from sklearn.decomposition import PCA

            n_components = max(1, min(len(valid_symbols) // 2, 5))
            pca = PCA(n_components=n_components)
            pca.fit(X_scaled)
            loadings = pca.components_.T.tolist()
            ev = pca.explained_variance_ratio_.tolist()
            cum_ev = float(np.sum(pca.explained_variance_ratio_))

    return {
        "symbols": valid_symbols,
        "loadings": [[safe_float(v, 0.0) for v in row] for row in loadings],
        "explained_variance": [safe_float(v, 0.0) for v in ev],
        "cumulative_variance": safe_float(cum_ev, 0.0),
        "n_components": int(n_components),
        "extract_method": extract_method,
        "rotation": rotation,
    }


def run_factor_score(
    symbols: list[str],
    factor_name: str,
    period: str,
    count: int,
    score_method: str = "variance_weighted",
    loadings: list[list[float]] | None = None,
    explained_variance: list[float] | None = None,
    source: str | None = "akshare",
) -> dict[str, Any]:
    """计算因子综合评分排名。"""
    factor_engine, api = get_factor_engine_and_api(source)

    latest_factors: dict[str, float] = {}
    factor_matrix: dict[str, pd.Series] = {}

    for sym in symbols:
        try:
            df = api.get_kline(sym, period=period, count=count)
            if df is None or df.empty:
                continue
            fac_series = factor_engine.calculate(df, factor_name)
            if fac_series is not None and not fac_series.empty:
                fac_series = fac_series.dropna()
                factor_matrix[sym] = fac_series
                latest_factors[sym] = float(fac_series.iloc[-1])
        except Exception as e:
            logger.debug("[Score] 标的 %s 获取失败: %s", sym, e)

    if len(latest_factors) < 2:
        raise ValueError(f"有效标的不足 2 个（实际 {len(latest_factors)}）")

    valid_symbols = list(latest_factors.keys())

    from sklearn.preprocessing import StandardScaler

    if loadings is not None and explained_variance is not None:
        combined = pd.DataFrame(factor_matrix).dropna()
        if combined.empty:
            raise ValueError("因子矩阵对齐后为空")
        X = combined.values
        X_scaled = StandardScaler().fit_transform(X)
        loadings_arr = np.array(loadings)
        ev_arr = np.array(explained_variance)

        if score_method == "variance_weighted":
            weights = ev_arr / (ev_arr.sum() + 1e-8)
        else:
            weights = np.ones(len(ev_arr)) / max(len(ev_arr), 1)

        x_last = X_scaled[-1]
        component_scores = loadings_arr * x_last[:, np.newaxis]
        composite_scores = (component_scores * weights).sum(axis=1)
        score_symbols = list(combined.columns)
    else:
        fac_vals = np.array([latest_factors[s] for s in valid_symbols])
        fac_std = (fac_vals - fac_vals.mean()) / (fac_vals.std() + 1e-8)
        composite_scores = fac_std
        score_symbols = valid_symbols
        weights = np.array([1.0])

    sorted_pairs = sorted(
        zip(score_symbols, composite_scores.tolist(), strict=False),
        key=lambda x: x[1],
        reverse=True,
    )

    score_rank = [
        {"rank": i + 1, "symbol": sym, "score": safe_float(score, 0.0)} for i, (sym, score) in enumerate(sorted_pairs)
    ]

    return {
        "score_rank": score_rank,
        "weights": [safe_float(w, 0.0) for w in weights.tolist()],
        "method": score_method,
        "n_assets": len(score_rank),
    }
