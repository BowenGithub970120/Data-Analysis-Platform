"""
Market Insight 结果构建器 — 重导出模块

重构说明 (2026-06-29):
  原 result_builder.py 中的函数已按职责拆分到各 builder 子模块和 orchestrator。
  本文件保留为兼容层，重导出所有公开函数，避免修改 __init__.py 及其他调用方。
"""

from .._orchestrator_utils import allocate_country_forecast  # noqa: F401
from ...infrastructure.builders.chart_builder import (  # noqa: F401
    build_country_line_rows,
    build_default_backcast_targets,
    build_forecast_timeline,
    build_total_line_rows,
    run_backcast_for_target,
    seasonal_decompose_series,
)
from ...infrastructure.builders.diagnostic_builder import (  # noqa: F401
    build_bias_review_preview,
    build_research_summary_text,
    build_selected_model_interpretation,
)
from ...infrastructure.builders.table_builder import (  # noqa: F401
    build_backtest_table,
    build_dynamic_field_payload,
    build_forecast_breakdown_rows,
    build_history_table,
    infer_dynamic_field_group,
)
from ...infrastructure.builders.version_builder import (  # noqa: F401
    build_forecast_version,
    build_saved_version_list,
)
from ..orchestrator import (  # noqa: F401
    _build_market_insight_result,
    calculate_market_insight,
)
