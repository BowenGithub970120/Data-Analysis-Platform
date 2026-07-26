"""
tearsheet_generator.py
======================
生成 7 类 Tear Sheet 的 ECharts option JSON。

Tear Sheet 类型：
  1. returns      - 收益率概览（累计收益 + 月度热力图）
  2. drawdown     - 回撤分析（瀑布图 + 最大回撤期间）
  3. rolling      - 滚动窗口指标（夏普/Beta/波动率）
  4. positions    - 持仓分析（持仓分布饼图 / 条形图）
  5. transactions - 交易分析（交易时间线 + 盈亏分布）
  6. ability      - 能力分析（Alpha/Beta/信息比率归因）
  7. risk         - 风险指标（VaR/CVaR/偏度/峰度）
"""

from __future__ import annotations

import calendar
import logging
from typing import Any

import numpy as np
import pandas as pd

from .metrics_engine import compute_perf_stats
from .rolling_metrics import compute_rolling_metrics

logger = logging.getLogger(__name__)


def compute_performance_report(
    returns: pd.Series,
    positions: pd.DataFrame | None = None,
    transactions: pd.DataFrame | None = None,
    benchmark_returns: pd.Series | None = None,
    window: int = 63,
) -> dict[str, Any]:
    """
    生成完整绩效报告（7 类 Tear Sheet）。

    参数
    ----
    returns : pd.Series
        日度收益率，index=DatetimeIndex
    positions : pd.DataFrame, optional
        每日持仓 DataFrame（列为标的代码，行为日期）
    transactions : pd.DataFrame, optional
        交易记录 DataFrame（需含 date/symbol/amount/price/txn_dollars 列）
    benchmark_returns : pd.Series, optional
        基准日度收益率

    返回
    ----
    dict：包含 metrics + tearsheets{returns,drawdown,rolling,positions,transactions,ability,risk}
    """
    r = returns.dropna()

    report: dict[str, Any] = {}

    # 全量指标
    report["metrics"] = compute_perf_stats(r, benchmark_returns)

    # Tear Sheets
    ts: dict[str, Any] = {}

    ts["returns"] = _returns_tearsheet(r, benchmark_returns)
    ts["drawdown"] = _drawdown_tearsheet(r)
    ts["rolling"] = compute_rolling_metrics(r, benchmark_returns, window)
    ts["positions"] = _positions_tearsheet(positions) if positions is not None else {}
    ts["transactions"] = _transactions_tearsheet(transactions, r) if transactions is not None else {}
    ts["ability"] = _ability_tearsheet(r, benchmark_returns)
    ts["risk"] = _risk_tearsheet(r)

    report["tearsheets"] = ts
    return report


# ── Tear Sheet 1：收益率概览 ─────────────────────────────────────────────


def _returns_tearsheet(r: pd.Series, benchmark: pd.Series | None) -> dict[str, Any]:
    cum = (1 + r).cumprod()
    dates = [d.strftime("%Y-%m-%d") for d in cum.index]
    cum_values = [round(float(v) - 1, 6) for v in cum.values]

    series = [
        {
            "name": "策略累计收益",
            "type": "line",
            "data": cum_values,
            "smooth": True,
            "lineStyle": {"width": 2},
            "areaStyle": {"opacity": 0.1},
        }
    ]

    if benchmark is not None:
        bc = (1 + benchmark.reindex(r.index).fillna(0)).cumprod()
        series.append(
            {
                "name": "基准累计收益",
                "type": "line",
                "data": [round(float(v) - 1, 6) for v in bc.values],
                "smooth": True,
                "lineStyle": {"width": 1, "type": "dashed"},
            }
        )

    cum_chart = {
        "xAxis": {"type": "category", "data": dates},
        "yAxis": {"type": "value", "name": "累计收益率"},
        "series": series,
        "legend": {"show": True},
        "tooltip": {"trigger": "axis"},
        "grid": {"left": "10%", "right": "5%"},
        "dataZoom": [{"type": "inside"}, {"type": "slider"}],
    }

    # 月度收益热力图
    monthly = _build_monthly_heatmap(r)

    return {"cum_chart": cum_chart, "monthly_heatmap": monthly}


def _build_monthly_heatmap(r: pd.Series) -> dict[str, Any]:
    """构建月度收益热力图（ECharts heatmap）"""
    monthly = r.groupby(r.index.to_period("M")).apply(lambda x: (1 + x).prod() - 1).sort_index()
    monthly.index = pd.PeriodIndex(monthly.index, freq="M")

    years = sorted(set(p.year for p in monthly.index))
    months = list(range(1, 13))
    month_names = [calendar.month_abbr[m] for m in months]

    data = []
    for p, v in monthly.items():
        y_idx = years.index(p.year)
        m_idx = p.month - 1
        data.append([m_idx, y_idx, round(float(v) * 100, 2)])  # 转为百分比

    return {
        "xAxis": {"type": "category", "data": month_names},
        "yAxis": {"type": "category", "data": [str(y) for y in years]},
        "series": [
            {
                "type": "heatmap",
                "data": data,
                "label": {"show": True, "formatter": "{c}%"},
            }
        ],
        "visualMap": {
            "min": -10,
            "max": 10,
            "calculable": True,
            "orient": "horizontal",
            "left": "center",
            "inRange": {"color": ["#e53e3e", "#fff", "#48bb78"]},
        },
        "tooltip": {
            "trigger": "item",
            "formatter": "{@[2]}%",
        },
    }


# ── Tear Sheet 2：回撤分析 ────────────────────────────────────────────────


def _drawdown_tearsheet(r: pd.Series) -> dict[str, Any]:
    cum = (1 + r).cumprod()
    rolling_max = cum.expanding().max()
    drawdown = (cum - rolling_max) / rolling_max

    dates = [d.strftime("%Y-%m-%d") for d in drawdown.index]
    dd_values = [round(float(v), 6) for v in drawdown.values]

    dd_chart = {
        "xAxis": {"type": "category", "data": dates},
        "yAxis": {"type": "value", "name": "回撤幅度"},
        "series": [
            {
                "name": "资金回撤",
                "type": "line",
                "data": dd_values,
                "smooth": False,
                "areaStyle": {"opacity": 0.5, "color": "#fc8181"},
                "lineStyle": {"color": "#e53e3e", "width": 1},
                "itemStyle": {"color": "#e53e3e"},
            }
        ],
        "tooltip": {"trigger": "axis"},
        "grid": {"left": "10%", "right": "5%"},
        "dataZoom": [{"type": "inside"}, {"type": "slider"}],
    }

    # Top-5 最大回撤区间
    top_dd = _find_top_drawdowns(drawdown, n=5)

    return {"drawdown_chart": dd_chart, "top_drawdowns": top_dd}


def _find_top_drawdowns(dd: pd.Series, n: int = 5) -> list[dict]:
    """找出 Top-N 最大回撤区间"""
    result = []
    dd_copy = dd.copy()

    for _ in range(n):
        if dd_copy.isna().all():
            break
        min_idx = dd_copy.idxmin()
        min_value = dd_copy.loc[min_idx]
        if isinstance(min_value, pd.Series):
            min_value = min_value.iloc[0] if len(min_value) > 0 else np.nan
        if pd.isna(min_value) or float(min_value) >= 0:
            break

        # 向前找峰值
        peak_slice = dd_copy[:min_idx]
        peak_idx = peak_slice.idxmax() if len(peak_slice) > 0 else min_idx

        # 向后找恢复点
        recovery_slice = dd_copy[min_idx:]
        recovery_candidates = recovery_slice[recovery_slice >= 0]
        recovery_idx = recovery_candidates.index[0] if len(recovery_candidates) > 0 else dd_copy.index[-1]

        result.append(
            {
                "peak_date": peak_idx.strftime("%Y-%m-%d"),
                "trough_date": min_idx.strftime("%Y-%m-%d"),
                "recovery_date": recovery_idx.strftime("%Y-%m-%d"),
                "max_drawdown": round(float(min_value) * 100, 2),
                "duration_days": max(0, (recovery_idx - peak_idx).days) if pd.notna(recovery_idx - peak_idx) else 0,
            }
        )

        # 清除该区间，避免重叠
        dd_copy[peak_idx:recovery_idx] = 0

    return result


# ── Tear Sheet 5：交易分析 ────────────────────────────────────────────────


def _transactions_tearsheet(
    txn: pd.DataFrame,
    returns: pd.Series,
) -> dict[str, Any]:
    if txn is None or len(txn) == 0:
        return {}

    # 盈亏分布直方图
    pnl_col = None
    for col in ("pnl", "pnl_rate", "profit", "return"):
        if col in txn.columns:
            pnl_col = col
            break

    pnl_hist = {}
    if pnl_col:
        pnl_vals = txn[pnl_col].dropna().tolist()
        bins = np.histogram(pnl_vals, bins=20)
        pnl_hist = {
            "xAxis": {"type": "category", "data": [round(float(v), 4) for v in bins[1][:-1]]},
            "yAxis": {"type": "value", "name": "交易次数"},
            "series": [
                {
                    "type": "bar",
                    "data": [int(v) for v in bins[0]],
                    "itemStyle": {"color": "#4299e1"},
                }
            ],
            "tooltip": {"trigger": "axis"},
        }

    # 交易时间线散点图
    timeline = {}
    if "date" in txn.columns and "side" in txn.columns:
        buys = txn[txn["side"] == "buy"].copy()
        sells = txn[txn["side"] == "sell"].copy()

        # 策略收益曲线 + 买卖点叠加
        cum = (1 + returns).cumprod()
        dates = [d.strftime("%Y-%m-%d") for d in cum.index]
        curve_map = {d.strftime("%Y-%m-%d"): round(float(v), 4) for d, v in cum.items()}

        buy_points = []
        for trade_date in pd.to_datetime(buys.get("date", pd.Series(dtype="datetime64[ns]")).tolist(), errors="coerce"):
            if pd.isna(trade_date):
                continue
            date_text = trade_date.strftime("%Y-%m-%d")
            if date_text in curve_map:
                buy_points.append([date_text, curve_map[date_text]])

        sell_points = []
        for trade_date in pd.to_datetime(
            sells.get("date", pd.Series(dtype="datetime64[ns]")).tolist(), errors="coerce"
        ):
            if pd.isna(trade_date):
                continue
            date_text = trade_date.strftime("%Y-%m-%d")
            if date_text in curve_map:
                sell_points.append([date_text, curve_map[date_text]])

        timeline = {
            "xAxis": {"type": "category", "data": dates},
            "yAxis": {"type": "value", "name": "累计净值"},
            "series": [
                {
                    "name": "净值",
                    "type": "line",
                    "data": [round(float(v), 4) for v in cum.values],
                    "smooth": True,
                    "lineStyle": {"width": 1.5},
                },
                {
                    "name": "买入",
                    "type": "scatter",
                    "data": buy_points,
                    "symbol": "triangle",
                    "symbolSize": 10,
                    "itemStyle": {"color": "#48bb78"},
                },
                {
                    "name": "卖出",
                    "type": "scatter",
                    "data": sell_points,
                    "symbol": "arrow",
                    "symbolRotate": 180,
                    "symbolSize": 10,
                    "itemStyle": {"color": "#fc8181"},
                },
            ],
            "legend": {"show": True},
            "tooltip": {"trigger": "axis"},
        }

    return {"pnl_histogram": pnl_hist, "trade_timeline": timeline}


# ── Tear Sheet 6：能力分析 ────────────────────────────────────────────────


def _ability_tearsheet(
    r: pd.Series,
    benchmark: pd.Series | None,
) -> dict[str, Any]:
    if benchmark is None:
        return {"message": "暂无基准数据，无法计算 Alpha/Beta 归因"}

    try:
        br = benchmark.reindex(r.index).fillna(0)
        common = pd.concat([r, br], axis=1, keys=["strategy", "benchmark"]).dropna()
    except Exception as _exc:
        logger.exception("Suppressed error in tearsheet_generator")
        return {"message": "基准数据格式异常，无法计算归因"}

    if common.shape[1] < 2:
        return {"message": "基准数据不足，无法计算归因"}

    if len(common) < 20:
        return {"message": "样本量不足，无法计算归因"}

    # 滚动 Alpha 归因
    alphas = []
    dates = []
    window = min(63, len(common) // 3)

    for i in range(window, len(common)):
        w = common.iloc[i - window : i]
        if w.shape[0] < window:
            continue
        cov_mat = np.cov(w["strategy"], w["benchmark"])
        var_bench = float(cov_mat[1, 1])
        beta_w = cov_mat[0, 1] / var_bench if abs(var_bench) > 1e-10 else 1.0
        alpha_w = (w["strategy"].mean() - beta_w * w["benchmark"].mean()) * 252
        alphas.append(round(float(alpha_w), 4))
        dates.append(common.index[i].strftime("%Y-%m-%d"))

    alpha_chart = {
        "xAxis": {"type": "category", "data": dates},
        "yAxis": {"type": "value", "name": "年化 Alpha"},
        "series": [
            {
                "name": f"滚动Alpha({window}日)",
                "type": "line",
                "data": alphas,
                "smooth": True,
                "markLine": {"data": [{"yAxis": 0}]},
            }
        ],
        "tooltip": {"trigger": "axis"},
    }

    return {"alpha_attribution_chart": alpha_chart}


# ── Tear Sheet 7：风险指标 ────────────────────────────────────────────────


def _risk_tearsheet(r: pd.Series) -> dict[str, Any]:
    metrics = compute_perf_stats(r)

    # 风险雷达图（标准化到 0-100）
    indicators = [
        {"name": "VaR(95%)", "max": 0.1},
        {"name": "CVaR(95%)", "max": 0.15},
        {"name": "波动率", "max": 0.5},
        {"name": "最大回撤", "max": 1.0},
        {"name": "偏度风险", "max": 3.0},
        {"name": "峰度风险", "max": 10.0},
    ]

    radar_values = [
        abs(metrics.get("var_95") or 0),
        abs(metrics.get("cvar_95") or 0),
        abs(metrics.get("volatility") or 0),
        abs(metrics.get("max_drawdown") or 0),
        abs(metrics.get("skewness") or 0),
        abs(metrics.get("kurtosis") or 0),
    ]

    radar_chart = {
        "radar": {"indicator": indicators},
        "series": [
            {
                "type": "radar",
                "data": [
                    {
                        "value": [round(float(v), 4) for v in radar_values],
                        "name": "风险分布",
                        "areaStyle": {"opacity": 0.3},
                    }
                ],
            }
        ],
        "tooltip": {},
    }

    # 收益率分布直方图
    r_pct = r.dropna() * 100
    bins = np.histogram(r_pct, bins=40)
    dist_chart = {
        "xAxis": {"type": "category", "data": [f"{round(float(v), 2)}%" for v in bins[1][:-1]]},
        "yAxis": {"type": "value", "name": "频次"},
        "series": [
            {
                "type": "bar",
                "data": [int(v) for v in bins[0]],
                "itemStyle": {"color": "#667eea"},
            }
        ],
        "tooltip": {"trigger": "axis"},
    }

    return {
        "risk_metrics": metrics,
        "risk_radar": radar_chart,
        "return_distribution": dist_chart,
    }


# ── 持仓分析（如有 positions 数据）──────────────────────────────────────


def _positions_tearsheet(positions: pd.DataFrame) -> dict[str, Any]:
    if positions is None or positions.empty:
        return {}

    # 最新持仓分布饼图
    latest = positions.iloc[-1].dropna()
    if "cash" in latest.index:
        latest = latest.drop("cash")
    total = latest.abs().sum()
    if total == 0:
        return {}

    pie_data = [
        {"name": str(col), "value": round(float(abs(v) / total * 100), 2)} for col, v in latest.items() if abs(v) > 0
    ]

    pie_chart = {
        "series": [
            {
                "type": "pie",
                "radius": "60%",
                "data": sorted(pie_data, key=lambda x: -x["value"])[:20],
                "label": {"show": True, "formatter": "{b}: {d}%"},
            }
        ],
        "tooltip": {"trigger": "item"},
        "legend": {"show": True, "type": "scroll"},
    }

    return {"position_pie": pie_chart}
