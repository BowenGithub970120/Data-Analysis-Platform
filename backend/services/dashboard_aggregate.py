"""dashboard 跨域读聚合（ADR-016「Service 聚合层」豁免）。

dashboard 无自有 domain/infra 层（见 dashboard/__init__.py），其 application 层
只聚合他域的 *只读* infrastructure service。按 ADR-016 收敛到 backend/services/，
与 market_data/infrastructure/market_insight_service.py 等既有 facade 同机制。
"""

from backend.src.apps.backtest.infrastructure.backtest_service import get_backtest_service
from backend.src.apps.macro_analysis.infrastructure.result_cache import ResultCache
from backend.src.apps.monitor.infrastructure.notification_service import NotificationService
from backend.src.apps.strategies.infrastructure.strategy_service import get_strategy_service
from backend.src.apps.trading.infrastructure.paper_trade_service import list_accounts as list_paper_accounts

__all__ = [
    "ResultCache",
    "NotificationService",
    "get_backtest_service",
    "get_strategy_service",
    "list_paper_accounts",
]
