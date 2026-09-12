"""
行情洞察预测服务（兼容门面）

说明：
- 真实实现已迁移至 `backend.src.apps.market_insight` DDD 分层结构
- MarketInsightService / get_market_insight_service 已迁至
  `backend.src.apps.market_insight.application.service`（ADR-029 第一步），
  此处保留 re-export 供 market_data 侧既有消费者使用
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
from backend.src.apps.market_insight.domain.config import (
    delete_market_insight_forecast_version,
    get_market_insight_runtime_config,
    get_market_insight_source_config,
    save_market_insight_forecast_version,
    set_market_insight_runtime_config,
    update_market_insight_target_config,
)
from backend.src.apps.market_insight.domain.constants import (
    MARKET_INSIGHT_DB_FILE,
)
from backend.src.apps.market_insight.domain.registry import insight_registry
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
    "MARKET_INSIGHT_DB_FILE",
    "MarketInsightService",
    "analyze_excel_structure",
    "calculate_factor_analysis",
    "calculate_market_insight",
    "delete_market_insight_forecast_version",
    "diagnose_factor_data",
    "get_available_indicators",
    "get_available_target_columns",
    "get_feature_column_schema",
    "get_market_insight_history_table",
    "get_market_insight_runtime_config",
    "get_market_insight_service",
    "get_market_insight_source_config",
    "get_market_insight_source_config_public",
    "get_training_feature_plan",
    "insight_registry",
    "save_market_insight_forecast_version",
    "set_market_insight_runtime_config",
    "sync_market_insight_excel_to_sqlite",
    "update_market_insight_target_config",
]
