"""
backend/modules/pyfolio_integration/__init__.py
===============================================
Pyfolio 绩效分析引擎包。

对外导出：
  - compute_performance_report(returns, positions, transactions, benchmark_returns)
  - compute_rolling_metrics(returns, benchmark_returns)
  - compute_factor_exposure(returns, factor_returns)
  - METRICS_EMPTY  # 空指标占位符

所有图表输出均为 ECharts option JSON，前端直接 setOption 渲染。
所有指标输出均为 Python dict，FastAPI 可直接 JSON 序列化。
"""

from .attribution_analysis import compute_attribution_analysis
from .capacity_analysis import compute_capacity_analysis
from .factor_exposure import compute_factor_exposure
from .metrics_engine import METRICS_EMPTY, compute_perf_stats
from .rolling_metrics import compute_rolling_metrics
from .round_trip_analysis import compute_round_trip_analysis
from .tearsheet_generator import compute_performance_report
from .turnover_calc import compute_turnover

__all__ = [
    "compute_perf_stats",
    "METRICS_EMPTY",
    "compute_performance_report",
    "compute_rolling_metrics",
    "compute_factor_exposure",
    "compute_turnover",
    "compute_capacity_analysis",
    "compute_round_trip_analysis",
    "compute_attribution_analysis",
]
