"""
因子分析引擎 — IC 自相关分析

来源: panda_factor/analysis/factor.py draw_ic_dacay() 中的 acf 部分
"""

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def calc_ic_autocorrelation(
    ic_series: pd.Series,
    nlags: int = 20,
) -> dict:
    """IC 自相关分析 (ACF)

    Args:
        ic_series: IC 时间序列 (calc_ic_series 的 ic 列)
        nlags: 最大滞后期数

    Returns:
        dict: {
            'acf': [acf_0, acf_1, ..., acf_nlags],
            'confint': [[lower_0, upper_0], ...],  # 95% 置信区间
            'q_stat': Q 统计量 (可选),
            'pvalues': p 值 (可选),
        }
    """
    ic_values = ic_series.dropna().values
    n = len(ic_values)

    if n < nlags + 2:
        logger.warning(f"IC 序列长度 {n} < nlags+2={nlags + 2}, 降低 nlags")
        nlags = max(1, n - 2)

    try:
        from statsmodels.tsa.stattools import acf

        result = acf(ic_values, nlags=nlags, qstat=True, alpha=0.05)
        # result: (acf_array, confint_array, q_stat_array, pvalues_array)
        acf_values = result[0].tolist()
        confint = result[1].tolist()
        q_stat = result[2].tolist() if len(result) > 2 else None
        pvalues = result[3].tolist() if len(result) > 3 else None
    except ImportError:
        # 手动实现简化版 ACF
        acf_values = _simple_acf(ic_values, nlags)
        # 95% 置信区间 ≈ ±1.96/sqrt(N)
        conf = 1.96 / np.sqrt(n)
        confint = [[v - conf, v + conf] for v in acf_values]
        q_stat = None
        pvalues = None

    return {
        "acf": acf_values,
        "confint": confint,
        "q_stat": q_stat,
        "pvalues": pvalues,
    }


def _simple_acf(x: np.ndarray, nlags: int) -> list:
    """简化版 ACF (不需要 statsmodels)"""
    n = len(x)
    mean = np.mean(x)
    var = np.var(x)
    if var == 0:
        return [1.0] + [0.0] * nlags

    acf_vals = [1.0]
    for lag in range(1, nlags + 1):
        cov = np.mean((x[: n - lag] - mean) * (x[lag:] - mean))
        acf_vals.append(round(cov / var, 4))
    return acf_vals
