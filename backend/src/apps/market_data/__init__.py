"""市场数据上下文

管理市场数据的采集、清洗、存储和分析。

Example:
    >>> from backend.src.apps.market_data import MarketDataService
    >>> from backend.src.apps.market_data.infrastructure.repositories import InMemoryMarketDataRepository
    >>> repo = InMemoryMarketDataRepository()
    >>> service = MarketDataService(repo, repo)
"""

from .api import macro_data_router, market_data_router, market_price_router
from .application import (
    BatchSaveMarketDataCommand,
    GetLatestPriceQuery,
    GetMarketDataQuery,
    GetSymbolQuery,
    ListMarketDataQuery,
    ListSymbolsQuery,
    MarketDataCommandHandler,
    MarketDataQueryHandler,
    SaveMarketDataCommand,
    SaveSymbolCommand,
)
from .domain import (
    AssetType,
    DataSource,
    MarketData,
    MarketDataRepository,
    MarketDataService,
    Symbol,
    SymbolRepository,
)
from .infrastructure import (
    InMemoryMarketDataRepository,
    InMemorySymbolRepository,
)

__all__ = [
    # Domain
    "MarketData",
    "Symbol",
    "DataSource",
    "AssetType",
    "MarketDataRepository",
    "SymbolRepository",
    "MarketDataService",
    # Application
    "SaveMarketDataCommand",
    "SaveSymbolCommand",
    "BatchSaveMarketDataCommand",
    "GetMarketDataQuery",
    "GetLatestPriceQuery",
    "ListMarketDataQuery",
    "ListSymbolsQuery",
    "GetSymbolQuery",
    "MarketDataCommandHandler",
    "MarketDataQueryHandler",
    # Infrastructure
    "InMemoryMarketDataRepository",
    "InMemorySymbolRepository",
    # API
    "market_data_router",
    "market_price_router",
    "macro_data_router",
]
