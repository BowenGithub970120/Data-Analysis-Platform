"""
factor_exposure.py
==================
简化版 Barra 风格因子暴露分析。
将策略收益分解到常见因子（市场/规模/动量/波动率）。

无需 alphalens，纯 pandas + numpy 实现，依赖最小。
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def compute_factor_exposure(
    returns: pd.Series,
    factor_returns: dict[str, pd.Series] | None = None,
    rolling_window: int = 63,
) -> dict[str, Any]:
    """
    计算策略对各因子的暴露度（Beta）。

    参数
    ----
    returns : pd.Series
        策略日度收益率
    factor_returns : dict, optional
        各因子日度收益率字典 {factor_name: pd.Series}
        若为 None，则使用内置模拟因子（市场/动量/波动率）
    rolling_window : int
        滚动窗口大小

    返回
    ----
    dict：包含
      factor_betas      - 各因子静态 Beta
      factor_r2         - 拟合 R²
      rolling_exposure  - 滚动因子暴露 ECharts option
      bar_chart         - 静态因子暴露条形图
    """
    r = returns.dropna()
    if len(r) < rolling_window:
        return {"message": "数据量不足，无法计算因子暴露"}

    if factor_returns is None:
        factor_returns = _build_synthetic_factors(r)

    # 对齐所有因子到策略收益时间轴
    df = pd.DataFrame({"strategy": r})
    for fname, fseries in factor_returns.items():
        df[fname] = fseries.reindex(r.index).fillna(0)

    df = df.dropna()
    if len(df) < rolling_window:
        return {"message": "因子数据对齐后样本量不足"}

    factor_names = [c for c in df.columns if c != "strategy"]
    X = df[factor_names].values
    y = df["strategy"].values

    # OLS 静态回归
    try:
        from numpy.linalg import lstsq

        betas, residuals, _, _ = lstsq(np.column_stack([np.ones(len(X)), X]), y, rcond=None)
        alpha_ols = betas[0]
        beta_ols = betas[1:]

        # R²
        y_pred = alpha_ols + X @ beta_ols
        ss_res = np.sum((y - y_pred) ** 2)
        ss_tot = np.sum((y - y.mean()) ** 2)
        r_squared = 1 - ss_res / ss_tot if ss_tot > 1e-10 else 0

        static_betas = {fname: round(float(b), 4) for fname, b in zip(factor_names, beta_ols, strict=False)}
    except Exception as e:
        logger.warning(f"OLS 回归失败: {e}")
        static_betas = {}
        r_squared = 0

    # 静态因子暴露条形图
    bar_chart = {
        "xAxis": {"type": "category", "data": list(static_betas.keys())},
        "yAxis": {"type": "value", "name": "因子 Beta"},
        "series": [
            {
                "type": "bar",
                "data": [
                    {"value": v, "itemStyle": {"color": "#48bb78" if v >= 0 else "#fc8181"}}
                    for v in static_betas.values()
                ],
                "label": {"show": True, "position": "insideTop"},
            }
        ],
        "tooltip": {"trigger": "axis"},
        "grid": {"left": "15%"},
    }

    # 滚动因子暴露折线图（仅展示第一个因子，通常是市场因子）
    rolling_chart = {}
    if factor_names:
        main_factor = factor_names[0]
        rolling_betas: list[float | None] = []
        dates: list[str] = []

        for i in range(rolling_window, len(df)):
            w = df.iloc[i - rolling_window : i]
            xw = w[main_factor].values
            yw = w["strategy"].values
            cov = np.cov(xw, yw)
            b = cov[0, 1] / cov[0, 0] if cov[0, 0] > 1e-10 else None
            rolling_betas.append(round(float(b), 4) if b is not None else None)
            dates.append(df.index[i].strftime("%Y-%m-%d"))

        rolling_chart = {
            "xAxis": {"type": "category", "data": dates},
            "yAxis": {"type": "value", "name": f"{main_factor} Beta"},
            "series": [
                {
                    "name": f"滚动 {main_factor} 暴露({rolling_window}日)",
                    "type": "line",
                    "data": rolling_betas,
                    "smooth": True,
                }
            ],
            "tooltip": {"trigger": "axis"},
        }

    return {
        "factor_betas": static_betas,
        "factor_r2": round(float(r_squared), 4),
        "bar_chart": bar_chart,
        "rolling_exposure": rolling_chart,
    }


def _build_synthetic_factors(r: pd.Series) -> dict[str, pd.Series]:
    """
    当无外部因子时，构建简化合成因子用于演示。
    实际使用时应替换为真实市场因子数据（如中证500、行业因子等）。
    """
    n = len(r)
    idx = r.index

    # 模拟市场因子（与策略有一定相关性的随机序列）
    np.random.seed(42)
    market = pd.Series(np.random.normal(0.0003, 0.015, n), index=idx, name="market")
    momentum = pd.Series(r.rolling(20).mean().shift(1).fillna(0), index=idx, name="momentum")
    volatility = pd.Series(-r.rolling(20).std().shift(1).fillna(0), index=idx, name="volatility")

    return {
        "market": market,
        "momentum": momentum,
        "volatility": volatility,
    }
