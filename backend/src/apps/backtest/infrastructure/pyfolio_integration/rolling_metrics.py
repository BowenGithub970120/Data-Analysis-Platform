"""
rolling_metrics.py
==================
计算滚动窗口指标（滚动夏普、滚动 Beta、滚动波动率、滚动最大回撤）。

返回 ECharts 图表 option JSON，前端直接 setOption 渲染。
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def _dates_to_str(index: pd.DatetimeIndex) -> list[str]:
    return [d.strftime("%Y-%m-%d") for d in index]


def compute_rolling_metrics(
    returns: pd.Series,
    benchmark_returns: pd.Series | None = None,
    window: int = 63,  # 约 3 个月
    risk_free: float = 0.0,
    periods: int = 252,
) -> dict[str, Any]:
    """
    计算滚动指标，返回 ECharts option dict。

    键：
      rolling_sharpe  - 滚动夏普比率折线图
      rolling_beta    - 滚动 Beta 折线图（需要 benchmark）
      rolling_vol     - 滚动年化波动率折线图
      rolling_drawdown - 滚动最大回撤折线图
    """
    r = returns.dropna()
    if len(r) < window:
        return {}

    rf_daily = risk_free / periods

    result: dict[str, Any] = {}

    # ── 滚动夏普 ──────────────────────────────────────────────────────
    rolling_mean = r.rolling(window).mean()
    rolling_std = r.rolling(window).std()
    rolling_sharpe = (rolling_mean - rf_daily) / rolling_std * np.sqrt(periods)
    rolling_sharpe = rolling_sharpe.dropna()

    result["rolling_sharpe"] = {
        "xAxis": {"type": "category", "data": _dates_to_str(rolling_sharpe.index)},
        "yAxis": {"type": "value", "name": "夏普比率"},
        "series": [
            {
                "name": f"滚动夏普({window}日)",
                "type": "line",
                "data": [round(v, 4) if not np.isnan(v) else None for v in rolling_sharpe.values],
                "smooth": True,
                "lineStyle": {"width": 2},
            }
        ],
        "tooltip": {"trigger": "axis"},
        "grid": {"left": "10%", "right": "5%"},
    }

    # ── 滚动年化波动率 ──────────────────────────────────────────────────
    rolling_vol = rolling_std.dropna() * np.sqrt(periods)

    result["rolling_vol"] = {
        "xAxis": {"type": "category", "data": _dates_to_str(rolling_vol.index)},
        "yAxis": {"type": "value", "name": "年化波动率"},
        "series": [
            {
                "name": f"滚动波动率({window}日)",
                "type": "line",
                "data": [round(float(v), 4) if not np.isnan(v) else None for v in rolling_vol.values],
                "smooth": True,
                "areaStyle": {"opacity": 0.2},
            }
        ],
        "tooltip": {"trigger": "axis"},
        "grid": {"left": "10%", "right": "5%"},
    }

    # ── 滚动最大回撤 ────────────────────────────────────────────────────
    cum = (1 + r).cumprod()
    rolling_max = cum.rolling(window).max()
    roll_dd = (cum - rolling_max) / rolling_max
    roll_dd = roll_dd.dropna()

    result["rolling_drawdown"] = {
        "xAxis": {"type": "category", "data": _dates_to_str(roll_dd.index)},
        "yAxis": {"type": "value", "name": "最大回撤"},
        "series": [
            {
                "name": f"滚动回撤({window}日)",
                "type": "line",
                "data": [round(float(v), 4) if not np.isnan(v) else None for v in roll_dd.values],
                "smooth": True,
                "areaStyle": {"opacity": 0.3},
                "lineStyle": {"color": "#e53e3e"},
                "itemStyle": {"color": "#e53e3e"},
            }
        ],
        "tooltip": {"trigger": "axis"},
        "grid": {"left": "10%", "right": "5%"},
    }

    # ── 滚动 Beta（需要 benchmark）──────────────────────────────────────
    if benchmark_returns is not None and len(benchmark_returns) > 0:
        br = benchmark_returns.dropna().reindex(r.index).dropna()
        r_aligned = r.reindex(br.index).dropna()

        if len(r_aligned) >= window:
            rolling_beta_vals: list[float | None] = []
            dates: list[str] = []

            for i in range(window - 1, len(r_aligned)):
                r_w = r_aligned.iloc[i - window + 1 : i + 1]
                b_w = br.reindex(r_w.index).dropna()
                r_w = r_w.reindex(b_w.index).dropna()
                if len(r_w) >= window // 2:
                    cov = np.cov(r_w, b_w)[0, 1]
                    var_b = b_w.var()
                    beta_v = cov / var_b if var_b > 1e-10 else None
                    rolling_beta_vals.append(round(float(beta_v), 4) if beta_v is not None else None)
                else:
                    rolling_beta_vals.append(None)
                dates.append(r_aligned.index[i].strftime("%Y-%m-%d"))

            result["rolling_beta"] = {
                "xAxis": {"type": "category", "data": dates},
                "yAxis": {"type": "value", "name": "Beta"},
                "series": [
                    {
                        "name": f"滚动Beta({window}日)",
                        "type": "line",
                        "data": rolling_beta_vals,
                        "smooth": True,
                        "markLine": {
                            "data": [{"yAxis": 1, "name": "Beta=1"}],
                            "lineStyle": {"type": "dashed", "color": "#999"},
                        },
                    }
                ],
                "tooltip": {"trigger": "axis"},
                "grid": {"left": "10%", "right": "5%"},
            }

    return result
