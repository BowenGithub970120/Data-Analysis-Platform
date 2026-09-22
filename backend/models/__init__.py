"""
backend.models — API 层 Pydantic 请求/响应 Schema
===================================================

【架构分层说明 (ADR-005: 模型层统一)】
本包（backend/models/）是 **API Schema 层**，仅包含 Pydantic BaseModel，
用于 FastAPI 路由的请求体解析和响应体序列化。

三层模型体系:
  ┌─────────────────────────────────────────────────────────┐
  │  backend/models/          ← Pydantic Schema（API 层）  │
  │    backtest.py             ← Request/Response DTO       │
  │    strategy.py             ← Request/Response DTO       │
  │    ...                    ← 仅做验证和序列化             │
  ├─────────────────────────────────────────────────────────┤
  │  src/apps/*/domain/       ← Dataclass（Domain 层）     │
  │    entities.py             ← 业务实体和值对象            │
  │    ...                    ← 包含业务逻辑和行为           │
  ├─────────────────────────────────────────────────────────┤
  │  backend/src/db/models/       ← SQLAlchemy ORM（DB 层）    │
  │    alert.py               ← AlertRule / AlertEvent ORM │
  │    strategy.py            ← Strategy / StrategyVersion │
  │    ...                    ← 仅负责持久化                │
  └─────────────────────────────────────────────────────────┘

同名文件（alert/strategy/market_insight）表示同一业务域，
但分属不同层次，不存在重复定义。
"""

from backend.models.alert import (
    AlertEventCreate,
    AlertEventResponse,
    AlertRuleCreate,
    AlertRuleResponse,
    AlertRuleUpdate,
    ChannelSettings,
    ChannelSettingsUpdate,
    ChannelTestRequest,
    ChannelTestResponse,
    ChannelTestResult,
    RuleTestPayload,
    RuleTestResponse,
)
from backend.models.break_even import (
    CalculationParams,
    CalculationResults,
    ScenarioCreate,
    ScenarioResponse,
    ScenarioUpdate,
)
from backend.models.logs import (
    DictItemBatchDelete,
    DictItemCreate,
    DictItemUpdate,
    DictTypeCreate,
    DictTypeUpdate,
    LoginLogCreate,
    OnlineUserStatusUpdate,
    OnlineUserUpsert,
    OperationLogCreate,
    SystemLogCreate,
)
from backend.models.market import (
    ProductCreate,
    ProductQuery,
    ProductUpdate,
)
from backend.models.market_insight import (
    SaveForecastVersionPayload,
    SaveRuntimeConfigPayload,
)
from backend.models.profit import (
    AdvancedAttributionRequest,  # noqa: F401
    BusinessCreate,
    BusinessRecord,
    BusinessUpdate,
    DraftResponse,
    DraftSave,
    EquityPoint,
    FactorExposureRequest,
    PerformanceRequest,
    RollingMetricsRequest,
    TradeRecord,
)
from backend.models.strategy import (
    StrategyCreateRequest,
    StrategyRegistryItem,
    StrategyResponse,
    StrategyUpdateRequest,
    StrategyVersionResponse,
    VersionCompareRequest,
    VersionCompareResponse,
    VersionRollbackRequest,
    VersionSaveRequest,
)

__all__ = [
    # Strategy models
    "StrategyCreateRequest",
    "StrategyUpdateRequest",
    "VersionSaveRequest",
    "VersionRollbackRequest",
    "VersionCompareRequest",
    "StrategyResponse",
    "StrategyVersionResponse",
    "VersionCompareResponse",
    "StrategyRegistryItem",
    # Market models
    "ProductCreate",
    "ProductUpdate",
    "ProductQuery",
    # Alert models
    "AlertRuleCreate",
    "AlertRuleUpdate",
    "AlertRuleResponse",
    "AlertEventCreate",
    "AlertEventResponse",
    "ChannelSettings",
    "ChannelSettingsUpdate",
    "RuleTestPayload",
    "RuleTestResponse",
    "ChannelTestRequest",
    "ChannelTestResult",
    "ChannelTestResponse",
    # Break-Even models
    "CalculationParams",
    "CalculationResults",
    "ScenarioCreate",
    "ScenarioUpdate",
    "ScenarioResponse",
    # Profit models
    "BusinessCreate",
    "BusinessUpdate",
    "BusinessRecord",
    "DraftSave",
    "DraftResponse",
    "EquityPoint",
    "TradeRecord",
    "PerformanceRequest",
    "RollingMetricsRequest",
    "FactorExposureRequest",
    # Market Insight models
    "SaveForecastVersionPayload",
    "SaveRuntimeConfigPayload",
    # Logs/Dict models
    "OperationLogCreate",
    "SystemLogCreate",
    "LoginLogCreate",
    "OnlineUserUpsert",
    "OnlineUserStatusUpdate",
    "DictTypeCreate",
    "DictTypeUpdate",
    "DictItemCreate",
    "DictItemUpdate",
    "DictItemBatchDelete",
]
