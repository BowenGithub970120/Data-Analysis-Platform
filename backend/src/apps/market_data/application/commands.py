"""市场数据上下文 - CQRS 命令"""

from dataclasses import dataclass
from datetime import date


@dataclass
class SaveMarketDataCommand:
    """保存市场数据命令"""

    symbol: str
    asset_type: str
    trade_date: date
    open: float
    high: float
    low: float
    close: float
    volume: float
    amount: float
    data_source: str


@dataclass
class SaveSymbolCommand:
    """保存标的命令"""

    symbol: str
    name: str
    asset_type: str
    exchange: str
    list_date: date | None = None
    delist_date: date | None = None


@dataclass
class BatchSaveMarketDataCommand:
    """批量保存市场数据命令"""

    data_list: list[SaveMarketDataCommand]
