"""市场数据上下文 - 基础设施层（简化实现）"""

from datetime import date

from ..domain.entities import MarketData, Symbol
from ..domain.repositories import MarketDataRepository, SymbolRepository


class InMemoryMarketDataRepository(MarketDataRepository):
    """内存版市场数据仓储（用于开发测试）"""

    def __init__(self):
        self._data: list[MarketData] = []
        self._id_counter = 1

    def save(self, data: MarketData) -> MarketData:
        if data.id is None:
            data.id = self._id_counter
            self._id_counter += 1
        self._data.append(data)
        return data

    def get_by_id(self, data_id: int) -> MarketData | None:
        for data in self._data:
            if data.id == data_id:
                return data
        return None

    def get_by_symbol_date(self, symbol: str, trade_date: date) -> MarketData | None:
        for data in self._data:
            if data.symbol == symbol and data.trade_date == trade_date:
                return data
        return None

    def list_by_symbol(self, symbol: str, start_date: date, end_date: date, limit: int = 1000) -> list[MarketData]:
        result = []
        for data in self._data:
            if data.symbol == symbol and start_date <= data.trade_date <= end_date:
                result.append(data)
        result.sort(key=lambda x: x.trade_date)
        return result[:limit]

    def list_by_date_range(
        self,
        start_date: date,
        end_date: date,
        symbols: list[str] | None = None,
        limit: int = 1000,
    ) -> list[MarketData]:
        result = []
        for data in self._data:
            if start_date <= data.trade_date <= end_date and (symbols is None or data.symbol in symbols):
                result.append(data)
        result.sort(key=lambda x: (x.symbol, x.trade_date))
        return result[:limit]


class InMemorySymbolRepository(SymbolRepository):
    """内存版标的仓储（用于开发测试）"""

    def __init__(self):
        self._symbols: list[Symbol] = []

    def save(self, symbol: Symbol) -> Symbol:
        self._symbols.append(symbol)
        return symbol

    def get_by_symbol(self, symbol: str) -> Symbol | None:
        for s in self._symbols:
            if s.symbol == symbol:
                return s
        return None

    def list_all(
        self,
        asset_type: str | None = None,
        is_active: bool | None = None,
        limit: int = 100,
    ) -> list[Symbol]:
        result = self._symbols.copy()
        if asset_type:
            result = [s for s in result if s.asset_type.value == asset_type]
        if is_active is not None:
            result = [s for s in result if s.is_active == is_active]
        return result[:limit]
