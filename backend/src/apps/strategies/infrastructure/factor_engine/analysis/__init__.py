"""
因子分析引擎模块

核心入口: FactorAnalyzer.run() — 一键完成 IC + 分组 + 多空 + 图表
"""

from .chart_serializer import (
    serialize_group_return,
    serialize_ic_autocorr,
    serialize_ic_decay,
    serialize_ic_density,
    serialize_ic_sequential,
    serialize_stats_tables,
)
from .factor_analyzer import FactorAnalyzer
from .group_backtest import calc_group_pnl, calc_group_stats, grouping_factor
from .ic_analyzer import calc_ic_series, calc_ic_summary
from .ic_autocorr import calc_ic_autocorrelation
from .ic_decay import calc_ic_decay, calc_pct_lag
from .orthogonal import OrthogonalAnalyzer

__all__ = [
    "FactorAnalyzer",
    "calc_ic_series",
    "calc_ic_summary",
    "grouping_factor",
    "calc_group_pnl",
    "calc_group_stats",
    "calc_pct_lag",
    "calc_ic_decay",
    "calc_ic_autocorrelation",
    "OrthogonalAnalyzer",
    "serialize_group_return",
    "serialize_ic_sequential",
    "serialize_ic_density",
    "serialize_ic_decay",
    "serialize_ic_autocorr",
    "serialize_stats_tables",
]
