"""市场数据上下文 - CQRS 查询"""

from dataclasses import dataclass
from datetime import date


@dataclass
class GetMarketDataQuery:
    """获取单条市场数据查询"""

    symbol: str
    trade_date: date


@dataclass
class GetLatestPriceQuery:
    """获取最新价格查询"""

    symbol: str


@dataclass
class ListMarketDataQuery:
    """获取市场数据列表查询"""

    symbol: str
    start_date: date
    end_date: date
    limit: int = 1000


@dataclass
class ListSymbolsQuery:
    """获取标的列表查询"""

    asset_type: str | None = None
    is_active: bool | None = None
    limit: int = 100


@dataclass
class GetSymbolQuery:
    """获取标的查询"""

    symbol: str
