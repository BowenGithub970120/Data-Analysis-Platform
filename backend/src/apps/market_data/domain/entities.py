"""市场数据上下文 - 领域实体"""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any


class DataSource(Enum):
    """数据源"""

    TUSHARE = "tushare"
    AKSHARE = "akshare"
    EASTMONEY = "eastmoney"
    MOCK = "mock"


class AssetType(Enum):
    """资产类型"""

    STOCK = "stock"
    FUTURES = "futures"
    OPTION = "option"
    INDEX = "index"
    FUND = "fund"


@dataclass
class MarketData:
    """
    市场数据聚合根

    代表一个标的在特定时间的市场数据。

    Attributes:
        id: 数据ID
        symbol: 标的代码
        asset_type: 资产类型
        trade_date: 交易日期
        open: 开盘价
        high: 最高价
        low: 最低价
        close: 收盘价
        volume: 成交量
        amount: 成交额
        data_source: 数据来源
    """

    id: int | None = None
    symbol: str = ""
    asset_type: AssetType = AssetType.STOCK
    trade_date: date = field(default_factory=date.today)
    open: float = 0.0
    high: float = 0.0
    low: float = 0.0
    close: float = 0.0
    volume: float = 0.0
    amount: float = 0.0
    data_source: DataSource = DataSource.MOCK
    created_at: datetime = field(default_factory=datetime.now)

    @property
    def change(self) -> float:
        """涨跌额"""
        return self.close - self.open

    @property
    def change_rate(self) -> float:
        """涨跌幅"""
        if self.open == 0:
            return 0.0
        return (self.close - self.open) / self.open

    @property
    def is_up(self) -> bool:
        """是否上涨"""
        return self.close >= self.open

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "symbol": self.symbol,
            "asset_type": self.asset_type.value,
            "trade_date": self.trade_date.isoformat(),
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "amount": self.amount,
            "change": self.change,
            "change_rate": self.change_rate,
            "data_source": self.data_source.value,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class Symbol:
    """
    标的实体

    代表一个交易标的信息。

    Attributes:
        symbol: 标的代码
        name: 标的名称
        asset_type: 资产类型
        exchange: 交易所
        list_date: 上市日期
        delist_date: 退市日期
        is_active: 是否在交易
    """

    symbol: str = ""
    name: str = ""
    asset_type: AssetType = AssetType.STOCK
    exchange: str = ""
    list_date: date | None = None
    delist_date: date | None = None
    is_active: bool = True

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "symbol": self.symbol,
            "name": self.name,
            "asset_type": self.asset_type.value,
            "exchange": self.exchange,
            "list_date": self.list_date.isoformat() if self.list_date else None,
            "delist_date": self.delist_date.isoformat() if self.delist_date else None,
            "is_active": self.is_active,
        }
