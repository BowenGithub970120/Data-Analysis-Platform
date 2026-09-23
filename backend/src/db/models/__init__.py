"""
backend.src.db.models — DB 层 SQLAlchemy ORM 模型
==============================================

【架构分层说明】
本包（backend/src/db/models/）是 **数据库 ORM 层**，包含 SQLAlchemy DeclarativeBase
子类，用于数据库表映射、关系定义和 Alembic 迁移。

与 backend/models/ 的关系（不冲突，各司其职）：
  ┌─────────────────────────────────────────────────────────┐
  │  backend/src/db/models/       ← SQLAlchemy ORM（DB 层）    │
  │    alert.py               ← AlertRule / AlertEvent ORM │
  │    strategy.py            ← Strategy / StrategyVersion │
  │    ...                                                  │
  ├─────────────────────────────────────────────────────────┤
  │  backend/models/          ← Pydantic Schema（API 层）  │
  │    alert.py               ← Request/Response DTO       │
  │    strategy.py            ← Request/Response DTO       │
  │    ...                                                  │
  └─────────────────────────────────────────────────────────┘

导入此包会将所有 ORM 类注册到 Base.metadata，
确保 Alembic 迁移能检测到全部表结构。

用法：
    from backend.src.db.models.backtest import BacktestHistory
    from backend.src.db.models.backtest_ddd import Backtest, BacktestOrder, BacktestPosition
"""

from backend.src.apps.strategies.infrastructure.factor_engine.models.factor_definition import (
    FactorDefinition,  # noqa: F401
)
from backend.src.db.models.alert import AlertEvent, AlertRule  # noqa: F401
from backend.src.db.models.backtest import BacktestHistory  # noqa: F401
from backend.src.db.models.backtest_ddd import Backtest, BacktestOrder, BacktestPosition  # noqa: F401
from backend.src.db.models.cattle_global.checkpoint import CrawlCheckpointORM  # noqa: F401
from backend.src.db.models.comparison import Comparison  # noqa: F401
from backend.src.db.models.crawl_log import CrawlLogORM  # noqa: F401
from backend.src.db.models.exchange import ExchangeAccountORM  # noqa: F401
from backend.src.db.models.experiment import ExperimentORM, ExperimentResultORM  # noqa: F401
from backend.src.db.models.live_trade import QuantStrategyPosition, QuantStrategyTrade  # noqa: F401
from backend.src.db.models.llm_provider import LLMProvider  # noqa: F401
from backend.src.db.models.llm_usage_log import LLMUsageLog  # noqa: F401
from backend.src.db.models.macro_source import MacroSourceData  # noqa: F401
from backend.src.db.models.market_insight import MarketInsightForecastVersion  # noqa: F401
from backend.src.db.models.market_insight_audit import MarketInsightAuditLog  # noqa: F401
from backend.src.db.models.market_sktime import (  # noqa: F401
    SktimeBiasReview,
    SktimeImpulseScenario,
    SktimeModelRecord,
    SktimePredictionRecord,
    SktimeTemplate,
    SktimeVersion,
)
from backend.src.db.models.minerva_price_index import MinervaPriceIndex  # noqa: F401
from backend.src.db.models.notification import (  # noqa: F401
    NotificationConfigORM,
    SignalLogORM,
    StrategyNotificationORM,
)
from backend.src.db.models.paper_trade import PaperAccount, PaperOrder, PaperPosition  # noqa: F401
from backend.src.db.models.prompt_template import PromptTemplate  # noqa: F401
from backend.src.db.models.reconciliation import ForecastReconciliation  # noqa: F401

# Shipping ORM 已迁移至 backend/src/apps/crawler/cattle_global/shipping/db/models.py
# from backend.src.db.models.shipping.shipping_crawl_log import ShippingCrawlLogORM  # noqa: F401
# from backend.src.db.models.shipping.shipping_price import ShippingPriceORM  # noqa: F401
# from backend.src.db.models.shipping.shipping_route import ShippingRouteORM  # noqa: F401
from backend.src.db.models.strategy import Strategy, StrategyVersion  # noqa: F401
from backend.src.db.models.workflow import WorkflowNodeOutputORM, WorkflowORM, WorkflowRunORM  # noqa: F401
from backend.src.db.models.workflow_log import WorkflowLogORM  # noqa: F401
