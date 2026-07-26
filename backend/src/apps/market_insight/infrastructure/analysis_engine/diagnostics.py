"""
analysis_engine.diagnostics — 残差诊断与白噪声检验（纯函数）

两模块（Insight / Sktime）共用，不含业务逻辑和 IO。
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def ljung_box_test(residuals: pd.Series, lags: int = 6) -> dict[str, float | str]:
    """
    Ljung-Box 白噪声检验。

    Returns dict with keys: sample_size, lb_q, lb_pvalue, lb_pass, method
    lb_pass=1.0 表示通过（残差为白噪声，p > 0.05），0.0 表示不通过，nan 表示样本量不足。
    """
    try:
        from statsmodels.stats.diagnostic import acorr_ljungbox

        r = residuals.dropna().astype(float)
        if len(r) <= lags + 2:
            return {
                "sample_size": len(r),
                "lb_q": np.nan,
                "lb_pvalue": np.nan,
                "lb_pass": np.nan,
                "method": "statsmodels",
            }
        out = acorr_ljungbox(r, lags=[lags], return_df=True)
        q = float(out["lb_stat"].iloc[0])
        p = float(out["lb_pvalue"].iloc[0])
        return {
            "sample_size": int(len(r)),
            "lb_q": q,
            "lb_pvalue": p,
            "lb_pass": float(p > 0.05),
            "method": "statsmodels",
        }
    except Exception as _exc:
        logger.exception("Suppressed error in diagnostics")
        r = residuals.dropna().astype(float)
        n = len(r)
        if n <= lags + 2:
            return {
                "sample_size": n,
                "lb_q": np.nan,
                "lb_pvalue": np.nan,
                "lb_pass": np.nan,
                "method": "fallback",
            }
        acfs = [0.0 if np.isnan(r.autocorr(lag=lag)) else float(r.autocorr(lag=lag)) for lag in range(1, lags + 1)]
        q = n * (n + 2) * sum((acfs[k - 1] ** 2) / (n - k) for k in range(1, lags + 1) if n - k > 0)
        return {
            "sample_size": n,
            "lb_q": float(q),
            "lb_pvalue": np.nan,
            "lb_pass": float(q < 12.59),
            "method": "fallback",
        }


def regression_diagnostics(
    x: pd.Series,
    y: pd.Series,
    residuals: pd.Series,
    model_fit_method: str = "ols",
    effective_df: float | None = None,
) -> dict[str, float | str | None]:
    """
    OLS 回归诊断：R²、t 统计量、p 值、Durbin-Watson。

    Returns dict with keys: sample_size, r2, coef_t_stat, coef_pvalue,
                             dw_stat, resid_autocorr_1, white_noise_pass, method,
                             model_fit_method, effective_df
    """
    df = pd.concat([x, y, residuals], axis=1).dropna()
    if len(df) < 8:
        return {
            "sample_size": len(df),
            "r2": np.nan,
            "coef_t_stat": np.nan,
            "coef_pvalue": np.nan,
            "dw_stat": np.nan,
            "resid_autocorr_1": np.nan,
            "white_noise_pass": np.nan,
            "method": "fallback",
            "model_fit_method": model_fit_method,
            "effective_df": effective_df,
        }
    try:
        import statsmodels.api as sm

        x_v = sm.add_constant(df.iloc[:, 0].astype(float).values)
        y_v = df.iloc[:, 1].astype(float).values
        model = sm.OLS(y_v, x_v).fit()
        resid = model.resid
        dw = sm.stats.stattools.durbin_watson(resid)
        return {
            "sample_size": int(len(df)),
            "r2": float(model.rsquared),
            "coef_t_stat": float(model.tvalues[1]) if len(model.tvalues) > 1 else np.nan,
            "coef_pvalue": float(model.pvalues[1]) if len(model.pvalues) > 1 else np.nan,
            "dw_stat": float(dw),
            "resid_autocorr_1": (float(pd.Series(resid).autocorr(lag=1)) if len(resid) > 1 else np.nan),
            "white_noise_pass": (float(abs(pd.Series(resid).autocorr(lag=1)) < 0.3) if len(resid) > 1 else np.nan),
            "method": "statsmodels",
            "model_fit_method": model_fit_method,
            "effective_df": effective_df,
        }
    except Exception as _exc:
        logger.exception("Suppressed error in diagnostics")
        return {
            "sample_size": int(len(df)),
            "r2": np.nan,
            "coef_t_stat": np.nan,
            "coef_pvalue": np.nan,
            "dw_stat": np.nan,
            "resid_autocorr_1": np.nan,
            "white_noise_pass": np.nan,
            "method": "fallback",
            "model_fit_method": model_fit_method,
            "effective_df": effective_df,
        }


# ── AR(1) 递归 Bootstrap ─────────────────────────────────────────────────────

BOOTSTRAP_N_ITERATIONS: int = 200
BOOTSTRAP_RNG_SEED: int = 42
BOOTSTRAP_AR1_THRESHOLD: float = 0.05


def bootstrap_residuals_ar1(
    residuals: pd.Series,
    predictions: pd.Series,
    n_iterations: int = BOOTSTRAP_N_ITERATIONS,
    ar1_threshold: float = BOOTSTRAP_AR1_THRESHOLD,
    rng_seed: int = BOOTSTRAP_RNG_SEED,
) -> dict[str, list[float] | float | int]:
    """
    递归 AR(1) Bootstrap 残差，生成预测置信区间。

    策略：
        1. 对残差拟合 AR(1)：resid_t = phi * resid_{t-1} + epsilon
        2. 若 |phi| < ar1_threshold → 回退为 i.i.d. 有放回抽样
        3. 否则 AR(1) 噪声传播生成模拟路径
        4. 对每个时点取 2.5% / 97.5% 分位数作为 95% 置信区间

    Args:
        residuals: 残差序列（时间序，对齐 predictions index）
        predictions: 预测序列
        n_iterations: Bootstrap 迭代次数
        ar1_threshold: AR(1) 系数绝对值阈值，低于此值视为 i.i.d.
        rng_seed: 随机数种子

    Returns:
        dict with keys: months, point_forecast, lower_band, upper_band,
                        confidence_level, n_iterations, method
    """
    res = residuals.dropna().astype(float)
    pred = predictions.dropna().astype(float)

    if len(res.values) < 5 or len(pred) < 2 or n_iterations < 10:
        return {
            "months": [str(idx) for idx in pred.index],
            "point_forecast": [float(v) for v in pred.values],
            "lower_band": [float(v) for v in pred.values],
            "upper_band": [float(v) for v in pred.values],
            "confidence_level": 0.95,
            "n_iterations": n_iterations,
            "method": "ar1_fallback_insufficient_data",
        }

    n_periods = len(pred)
    rng = np.random.default_rng(rng_seed)
    res_values = res.values

    # ── 拟合 AR(1) ──────────────────────────────────────────────────────
    res_lag = res.shift(1).dropna().values
    res_curr = res.iloc[1:].values
    if len(res_lag) < 2:
        phi = 0.0
    else:
        cov_matrix = np.cov(res_lag, res_curr, ddof=0)
        var_lag = np.var(res_lag)
        phi = float(cov_matrix[0, 1] / var_lag) if var_lag > 1e-10 else 0.0

    # ── 噪声 epsilon ────────────────────────────────────────────────────
    if abs(phi) < ar1_threshold or np.isnan(phi):
        # 回退到 i.i.d. Bootstrap
        simulated = np.empty((n_iterations, n_periods), dtype=float)
        for i in range(n_iterations):
            sampled_residuals = rng.choice(res_values, size=n_periods, replace=True)
            simulated[i] = pred.values + sampled_residuals
        method = "iid_fallback"
    else:
        # AR(1) 递归传播
        # epsilon_t = resid_t - phi * resid_{t-1}
        eps_values = res_curr - phi * res_lag
        eps_values = eps_values[~np.isnan(eps_values)]
        if len(eps_values) < 2:
            eps_values = res_values

        simulated = np.empty((n_iterations, n_periods), dtype=float)
        last_residual = float(res_values[-1])

        for i in range(n_iterations):
            path_residuals = np.empty(n_periods, dtype=float)
            prev_resid = last_residual
            for t in range(n_periods):
                eps = rng.choice(eps_values, size=1, replace=True)[0]
                current_resid = phi * prev_resid + eps
                path_residuals[t] = current_resid
                prev_resid = current_resid
            simulated[i] = pred.values + path_residuals
        method = "ar1_recursive"

    lower = np.percentile(simulated, 2.5, axis=0)
    upper = np.percentile(simulated, 97.5, axis=0)

    months = [str(idx) for idx in pred.index]
    return {
        "months": months,
        "point_forecast": [float(v) for v in pred.values],
        "lower_band": [float(v) for v in lower],
        "upper_band": [float(v) for v in upper],
        "confidence_level": 0.95,
        "n_iterations": int(n_iterations),
        "method": method,
    }


# ── 相空间与 Bootstrap ──────────────────────────────────────────────────────


def compute_phase_space(series: pd.Series) -> tuple[list[float], list[float], float, float]:
    """
    构建相空间散点 (y_t vs y_{t-1}) 并计算 OLS 回归线。

    Returns:
        (phase_space_x, phase_space_y, slope, intercept)
        x = y_t (当前值), y = y_{t-1} (滞后一期值)
    """
    s = series.dropna().astype(float)
    if len(s) < 3:
        return [], [], float("nan"), float("nan")

    x_vals = s.iloc[1:].values
    y_vals = s.iloc[:-1].values

    mask = ~(np.isnan(x_vals) | np.isnan(y_vals))
    x_vals = x_vals[mask]
    y_vals = y_vals[mask]

    if len(x_vals) < 2:
        return list(x_vals), list(y_vals), float("nan"), float("nan")

    # 过滤 inf 值（会导致 SVD 不收敛）
    finite_mask = np.isfinite(x_vals) & np.isfinite(y_vals)
    x_vals = x_vals[finite_mask]
    y_vals = y_vals[finite_mask]
    if len(x_vals) < 2:
        return list(x_vals), list(y_vals), float("nan"), float("nan")

    try:
        slope, intercept = np.polyfit(x_vals, y_vals, 1)
    except (np.linalg.LinAlgError, ValueError):
        return list(x_vals), list(y_vals), float("nan"), float("nan")
    return [float(v) for v in x_vals], [float(v) for v in y_vals], float(slope), float(intercept)


def bootstrap_residuals(
    residuals: pd.Series,
    predictions: pd.Series,
    n_iterations: int = 200,
) -> dict[str, list[float] | float | int]:
    """
    对残差做 Bootstrap 重采样，生成预测置信区间。

    策略：从残差中有放回抽样，加到预测值上，重复 n_iterations 次，
         对每个时点取 2.5% / 97.5% 分位数作为 95% 置信区间。

    Returns dict with keys: months, point_forecast, lower_band, upper_band,
                             confidence_level, n_iterations
    """
    res = residuals.dropna().astype(float)
    pred = predictions.dropna().astype(float)

    # Bootstrap 随机有放回抽样不需要 index 对齐；残差作为采样池，预测 index 仅用于最终输出标签
    if len(res.values) < 2 or len(pred) < 2 or n_iterations < 10:
        return {
            "months": [str(idx) for idx in pred.index],
            "point_forecast": [float(v) for v in pred.values],
            "lower_band": [float(v) for v in pred.values],
            "upper_band": [float(v) for v in pred.values],
            "confidence_level": 0.95,
            "n_iterations": n_iterations,
        }

    n_periods = len(pred)
    rng = np.random.default_rng(42)
    res_values = res.values

    # Bootstrap: (n_iterations, n_periods) 的模拟矩阵
    simulated = np.empty((n_iterations, n_periods), dtype=float)
    for i in range(n_iterations):
        sampled_residuals = rng.choice(res_values, size=n_periods, replace=True)
        simulated[i] = pred.values + sampled_residuals

    lower = np.percentile(simulated, 2.5, axis=0)
    upper = np.percentile(simulated, 97.5, axis=0)

    months = [str(idx) for idx in pred.index]
    return {
        "months": months,
        "point_forecast": [float(v) for v in pred.values],
        "lower_band": [float(v) for v in lower],
        "upper_band": [float(v) for v in upper],
        "confidence_level": 0.95,
        "n_iterations": int(n_iterations),
    }
