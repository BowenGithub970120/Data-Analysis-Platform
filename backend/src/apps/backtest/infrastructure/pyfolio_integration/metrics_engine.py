"""
metrics_engine.py
=================
封装 pyfolio / empyrical 的全量绩效指标计算。

主函数：compute_perf_stats(returns, benchmark_returns=None)
返回结构化 dict，FastAPI 直接序列化为 JSON。

依赖：empyrical（随 pyfolio-alpha 安装），pandas，numpy
在缺少 pyfolio/empyrical 时自动降级到内置计算，确保主后端可正常启动。
"""

from __future__ import annotations

import logging
import math
import warnings
from contextlib import suppress
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# 空指标占位符（前端用于 loading 状态）
METRICS_EMPTY: dict[str, Any] = {
    "total_return": None,
    "annual_return": None,
    "sharpe_ratio": None,
    "calmar_ratio": None,
    "sortino_ratio": None,
    "omega_ratio": None,
    "max_drawdown": None,
    "max_drawdown_duration": None,
    "volatility": None,
    "alpha": None,
    "beta": None,
    "information_ratio": None,
    # positive_day_ratio 是「日收益 > 0 的占比」的明确名字；win_rate 保留为兼容别名，
    # 它与引擎层的「交易胜率」（盈利笔数 / 总笔数）同名不同义，前端一律用新名字。
    "positive_day_ratio": None,
    "win_rate": None,
    "avg_win": None,
    "avg_loss": None,
    "skewness": None,
    "kurtosis": None,
    "var_95": None,
    "cvar_95": None,
    "tail_ratio": None,
    "downside_volatility": None,
}


def _safe(v):
    """将 NaN/Inf 替换为 None，保证 JSON 可序列化"""
    if v is None:
        return None
    try:
        if math.isnan(v) or math.isinf(v):
            return None
        return round(float(v), 6)
    except (TypeError, ValueError):
        return None


def _safe_annual_return(values: pd.Series, periods: int) -> float | None:
    clean = values.dropna()
    if len(clean) == 0:
        return None
    cumulative = float((1 + clean).prod() - 1)
    years = len(clean) / periods
    if years <= 0:
        return None
    if cumulative <= -1:
        return -1.0
    annualized = (1 + cumulative) ** (1 / years) - 1
    return annualized if np.isfinite(annualized) else None


def _safe_sharpe_ratio(values: pd.Series, risk_free: float, periods: int) -> float | None:
    clean = values.dropna()
    if len(clean) == 0:
        return None
    excess = clean - (risk_free / periods)
    std = float(excess.std(ddof=1))
    if std <= 1e-12 or not np.isfinite(std):
        mean_excess = float(excess.mean()) if len(excess) else 0.0
        return 0.0 if abs(mean_excess) <= 1e-12 else None
    sharpe = float(excess.mean()) / std * np.sqrt(periods)
    return sharpe if np.isfinite(sharpe) else None


def _safe_downside_risk(values: pd.Series, periods: int) -> float | None:
    clean = values.dropna()
    downside = clean[clean < 0]
    if len(downside) == 0:
        return 0.0
    downside_std = float(np.sqrt(np.mean(np.square(downside)))) * np.sqrt(periods)
    return downside_std if np.isfinite(downside_std) else None


def _safe_sortino_ratio(values: pd.Series, annual_return: float | None, periods: int) -> float | None:
    downside_risk = _safe_downside_risk(values, periods)
    if annual_return is None:
        return None
    if downside_risk is None:
        return None
    if downside_risk <= 1e-12:
        clean = values.dropna()
        if len(clean) == 0:
            return 0.0
        return 0.0 if (clean >= 0).all() else None
    sortino = annual_return / downside_risk
    return sortino if np.isfinite(sortino) else None


def _safe_calmar_ratio(annual_return: float | None, max_drawdown: float | None) -> float | None:
    if annual_return is None or max_drawdown is None:
        return None
    max_dd_abs = abs(float(max_drawdown))
    if max_dd_abs <= 1e-12:
        return 0.0 if abs(annual_return) <= 1e-12 else None
    calmar = annual_return / max_dd_abs
    return calmar if np.isfinite(calmar) else None


def _safe_omega_ratio(values: pd.Series) -> float | None:
    clean = values.dropna()
    if len(clean) == 0:
        return None
    gains = float(clean[clean > 0].sum())
    losses = abs(float(clean[clean < 0].sum()))
    if losses <= 1e-12:
        return gains if gains > 0 else 0.0
    return gains / losses


def _safe_pct_tail_ratio(values: pd.Series) -> float | None:
    clean = values.dropna()
    if len(clean) == 0:
        return None
    upper = float(np.percentile(clean, 95))
    lower = float(np.percentile(clean, 5))
    lower_abs = abs(lower)
    if lower_abs <= 1e-12:
        return 0.0 if abs(upper) <= 1e-12 else None
    tail_ratio = upper / lower_abs
    return tail_ratio if np.isfinite(tail_ratio) else None


def compute_perf_stats(
    returns: pd.Series,
    benchmark_returns: pd.Series | None = None,
    risk_free: float = 0.0,
    periods: int = 252,
) -> dict[str, Any]:
    """
    计算全维度绩效指标。
    """
    if returns is None or len(returns) == 0:
        return METRICS_EMPTY.copy()

    returns = returns.dropna()
    if len(returns) == 0:
        return METRICS_EMPTY.copy()

    if benchmark_returns is not None and len(benchmark_returns) > 0:
        returns, benchmark_returns = returns.align(benchmark_returns.dropna(), join="inner")
        returns = returns.dropna()
        benchmark_returns = benchmark_returns.dropna()
        if len(returns) == 0:
            return METRICS_EMPTY.copy()
    else:
        benchmark_returns = None

    try:
        import empyrical as ep

        with warnings.catch_warnings(), suppress(RuntimeWarning, FloatingPointError, ZeroDivisionError, ValueError):
            warnings.simplefilter("ignore", RuntimeWarning)

            annual_return_raw = _safe_annual_return(returns, periods)
            volatility = _safe(ep.annual_volatility(returns, period="daily"))
            downside_volatility = _safe_downside_risk(returns, periods)
            max_drawdown = _safe(ep.max_drawdown(returns))
            sortino_ratio = _safe_sortino_ratio(returns, annual_return_raw, periods)
            omega_ratio = _safe_omega_ratio(returns)
            tail_ratio = _safe_pct_tail_ratio(returns)
            sharpe_ratio = _safe_sharpe_ratio(returns, risk_free, periods)
            calmar_ratio = _safe_calmar_ratio(annual_return_raw, max_drawdown)

            metrics = {
                "total_return": _safe(ep.cum_returns_final(returns)),
                "annual_return": _safe(annual_return_raw),
                "sharpe_ratio": _safe(sharpe_ratio),
                "calmar_ratio": _safe(calmar_ratio),
                "sortino_ratio": _safe(sortino_ratio),
                "omega_ratio": _safe(omega_ratio),
                "max_drawdown": max_drawdown,
                "volatility": volatility,
                "downside_volatility": _safe(downside_volatility),
                "tail_ratio": _safe(tail_ratio),
                "positive_day_ratio": _safe((returns > 0).mean()),
                "win_rate": _safe((returns > 0).mean()),
                "avg_win": _safe(returns[returns > 0].mean() if (returns > 0).any() else None),
                "avg_loss": _safe(returns[returns < 0].mean() if (returns < 0).any() else None),
                "skewness": _safe(returns.skew()),
                "kurtosis": _safe(returns.kurt()),
            }

            metrics["var_95"] = _safe(-np.percentile(returns.dropna(), 5))
            sorted_r = returns.dropna().sort_values()
            cutoff = int(len(sorted_r) * 0.05)
            metrics["cvar_95"] = _safe(-sorted_r.iloc[:cutoff].mean() if cutoff > 0 else None)

            if benchmark_returns is not None and len(benchmark_returns) > 1:
                metrics["alpha"] = _safe(
                    ep.alpha(returns, benchmark_returns, risk_free=risk_free / periods, period="daily")
                )
                metrics["beta"] = _safe(ep.beta(returns, benchmark_returns))
                excess = returns - benchmark_returns
                excess_std = excess.std()
                metrics["information_ratio"] = _safe(
                    excess.mean() / excess_std * np.sqrt(periods) if excess_std and excess_std > 1e-12 else None
                )
            else:
                metrics["alpha"] = None
                metrics["beta"] = None
                metrics["information_ratio"] = None

            cum = ep.cum_returns(returns, starting_value=1)
            rolling_max = cum.expanding().max()
            drawdown_series = cum / rolling_max - 1
            in_drawdown = drawdown_series < 0
            max_dd_duration = 0
            current = 0
            for v in in_drawdown:
                if v:
                    current += 1
                    max_dd_duration = max(max_dd_duration, current)
                else:
                    current = 0
            metrics["max_drawdown_duration"] = max_dd_duration

            return metrics

    except ImportError:
        logger.warning("empyrical 未安装，使用内置计算（精度略低）")
        return _compute_builtin(returns, benchmark_returns, risk_free, periods)
    except Exception as exc:
        logger.warning("empyrical 指标计算失败，已回退到内置计算: %s", exc)
        return _compute_builtin(returns, benchmark_returns, risk_free, periods)


def _compute_builtin(returns, benchmark_returns, risk_free, periods) -> dict[str, Any]:
    """不依赖 empyrical 的内置计算（fallback）"""
    r = returns.dropna()
    if len(r) == 0:
        return METRICS_EMPTY.copy()

    cum = (1 + r).cumprod()
    total_return = cum.iloc[-1] - 1 if len(cum) > 0 else 0
    n_years = len(r) / periods
    annual_return = (1 + total_return) ** (1 / n_years) - 1 if n_years > 0 else 0

    std = r.std() * np.sqrt(periods)
    rf_daily = risk_free / periods
    sharpe = (r.mean() - rf_daily) / r.std() * np.sqrt(periods) if r.std() > 1e-12 else 0

    rolling_max = cum.expanding().max()
    drawdown = (cum - rolling_max) / rolling_max
    max_dd = drawdown.min()

    calmar = -annual_return / max_dd if max_dd < -1e-12 else 0
    downside = _safe_downside_risk(r, periods)
    sortino = _safe_sortino_ratio(r, annual_return, periods)

    var_95 = -np.percentile(r, 5)
    sorted_r = r.sort_values()
    cutoff = int(len(sorted_r) * 0.05)
    cvar_95 = -sorted_r.iloc[:cutoff].mean() if cutoff > 0 else var_95

    metrics = {
        "total_return": _safe(total_return),
        "annual_return": _safe(annual_return),
        "sharpe_ratio": _safe(sharpe),
        "calmar_ratio": _safe(calmar),
        "sortino_ratio": _safe(sortino),
        "omega_ratio": _safe(_safe_omega_ratio(r)),
        "max_drawdown": _safe(max_dd),
        "max_drawdown_duration": None,
        "volatility": _safe(std),
        "alpha": None,
        "beta": None,
        "information_ratio": None,
        "positive_day_ratio": _safe((r > 0).mean()),
        "win_rate": _safe((r > 0).mean()),
        "avg_win": _safe(r[r > 0].mean() if (r > 0).any() else None),
        "avg_loss": _safe(r[r < 0].mean() if (r < 0).any() else None),
        "skewness": _safe(r.skew()),
        "kurtosis": _safe(r.kurt()),
        "var_95": _safe(var_95),
        "cvar_95": _safe(cvar_95),
        "tail_ratio": _safe(_safe_pct_tail_ratio(r)),
        "downside_volatility": _safe(downside),
    }

    if benchmark_returns is not None:
        br = benchmark_returns.dropna().reindex(r.index).dropna()
        common_r = r.reindex(br.index).dropna()
        if len(common_r) > 10:
            cov = np.cov(common_r, br.reindex(common_r.index))[0, 1]
            var_b = br.var()
            beta = cov / var_b if var_b > 1e-12 else None
            alpha = annual_return - risk_free - (beta or 0) * ((1 + br.mean()) ** periods - 1 - risk_free)
            metrics["alpha"] = _safe(alpha)
            metrics["beta"] = _safe(beta)
            excess = common_r - br.reindex(common_r.index)
            excess_std = excess.std()
            metrics["information_ratio"] = _safe(
                excess.mean() / excess_std * np.sqrt(periods) if excess_std > 1e-12 else None
            )

    return metrics
