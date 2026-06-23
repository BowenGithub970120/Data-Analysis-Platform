"""市场数据上下文 - 仓储接口"""

from abc import ABC, abstractmethod
from datetime import date

from .entities import MarketData, Symbol


class MarketDataRepository(ABC):
    """市场数据仓储接口"""

    @abstractmethod
    def save(self, data: MarketData) -> MarketData:
        """保存市场数据"""
        raise NotImplementedError()

    @abstractmethod
    def get_by_id(self, data_id: int) -> MarketData | None:
        """根据ID获取市场数据"""
        raise NotImplementedError()

    @abstractmethod
    def get_by_symbol_date(
        self,
        symbol: str,
        trade_date: date,
    ) -> MarketData | None:
        """根据标的代码和日期获取市场数据"""
        raise NotImplementedError()

    @abstractmethod
    def list_by_symbol(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
        limit: int = 1000,
    ) -> list[MarketData]:
        """根据标的代码获取市场数据列表"""
        raise NotImplementedError()

    @abstractmethod
    def list_by_date_range(
        self,
        start_date: date,
        end_date: date,
        symbols: list[str] | None = None,
        limit: int = 1000,
    ) -> list[MarketData]:
        """根据日期范围获取市场数据"""
        raise NotImplementedError()


class SymbolRepository(ABC):
    """标的仓储接口"""

    @abstractmethod
    def save(self, symbol: Symbol) -> Symbol:
        """保存标的"""
        raise NotImplementedError()

    @abstractmethod
    def get_by_symbol(self, symbol: str) -> Symbol | None:
        """根据代码获取标的"""
        raise NotImplementedError()

    @abstractmethod
    def list_all(
        self,
        asset_type: str | None = None,
        is_active: bool | None = None,
        limit: int = 100,
    ) -> list[Symbol]:
        """获取所有标的"""
        raise NotImplementedError()
