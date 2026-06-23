"""市场数据上下文 - 查询处理器"""

from ..domain.entities import MarketData, Symbol
from ..domain.repositories import MarketDataRepository, SymbolRepository
from ..domain.services import MarketDataService
from .queries import (
    GetLatestPriceQuery,
    GetMarketDataQuery,
    GetSymbolQuery,
    ListMarketDataQuery,
    ListSymbolsQuery,
)


class MarketDataQueryHandler:
    """市场数据查询处理器"""

    def __init__(
        self,
        data_repo: MarketDataRepository,
        symbol_repo: SymbolRepository,
        service: MarketDataService,
    ):
        self._data_repo = data_repo
        self._symbol_repo = symbol_repo
        self._service = service

    def handle_get_market_data(self, query: GetMarketDataQuery) -> MarketData | None:
        """处理获取单条市场数据查询"""
        return self._data_repo.get_by_symbol_date(query.symbol, query.trade_date)

    def handle_get_latest_price(self, query: GetLatestPriceQuery) -> float | None:
        """处理获取最新价格查询"""
        return self._service.get_latest_price(query.symbol)

    def handle_list_market_data(self, query: ListMarketDataQuery) -> list[MarketData]:
        """处理获取市场数据列表查询"""
        return self._data_repo.list_by_symbol(query.symbol, query.start_date, query.end_date, query.limit)

    def handle_list_symbols(self, query: ListSymbolsQuery) -> list[Symbol]:
        """处理获取标的列表查询"""
        return self._symbol_repo.list_all(
            asset_type=query.asset_type,
            is_active=query.is_active,
            limit=query.limit,
        )

    def handle_get_symbol(self, query: GetSymbolQuery) -> Symbol | None:
        """处理获取标的查询"""
        return self._symbol_repo.get_by_symbol(query.symbol)
