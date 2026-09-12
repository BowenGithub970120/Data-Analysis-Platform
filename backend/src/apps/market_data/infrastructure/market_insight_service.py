"""
行情洞察预测服务（兼容门面）

说明：
- 真实实现已迁移至 `backend.src.apps.market_insight` DDD 分层结构
- MarketInsightService / get_market_insight_service 已迁至
  `backend.src.apps.market_insight.application.service`（ADR-029 第一步），
  此处保留 re-export 供 market_data 侧既有消费者使用
- domain 层符号（config/constants/registry）不再经此 re-export——
  该层依赖是跨模块 infra→domain WARN 的来源且无消费者（ADR-029 治理）
- 旧模块路径 `backend.src.apps.market_insight` 仍可通过 shim 访问
"""

from __future__ import annotations

from backend.src.apps.market_insight.application.orchestrator import (
    calculate_market_insight,
)
from backend.src.apps.market_insight.application.service import (
    MarketInsightService,
    get_market_insight_service,
)
from backend.src.apps.market_insight.infrastructure.data_sources.available_columns import (
    get_available_target_columns,
    get_feature_column_schema,
)
from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
    analyze_excel_structure,
    get_market_insight_source_config_public,
)
from backend.src.apps.market_insight.infrastructure.data_sources.history_table_pivot import (
    get_market_insight_history_table,
)
from backend.src.apps.market_insight.infrastructure.data_sources.history_table_sync import (
    sync_market_insight_excel_to_sqlite,
)
from backend.src.apps.market_insight.infrastructure.data_sources.training_feature_plan import (
    get_training_feature_plan,
)

# ── 因子分析服务（独立模块，未迁移）──────────────────────────────────────────
from backend.src.apps.market_insight.infrastructure.market_insight_factor_service import (
    calculate_factor_analysis,
    diagnose_factor_data,
    get_available_indicators,
)

__all__ = [
    "MarketInsightService",
    "analyze_excel_structure",
    "calculate_factor_analysis",
    "calculate_market_insight",
    "diagnose_factor_data",
    "get_available_indicators",
    "get_available_target_columns",
    "get_feature_column_schema",
    "get_market_insight_history_table",
    "get_market_insight_service",
    "get_market_insight_source_config_public",
    "get_training_feature_plan",
    "sync_market_insight_excel_to_sqlite",
]
