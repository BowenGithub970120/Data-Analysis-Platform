"""市场数据上下文 - 命令处理器"""

from ..domain.entities import AssetType, DataSource, MarketData, Symbol
from ..domain.repositories import MarketDataRepository, SymbolRepository
from .commands import (
    BatchSaveMarketDataCommand,
    SaveMarketDataCommand,
    SaveSymbolCommand,
)


class MarketDataCommandHandler:
    """市场数据命令处理器"""

    def __init__(self, data_repo: MarketDataRepository, symbol_repo: SymbolRepository):
        self._data_repo = data_repo
        self._symbol_repo = symbol_repo

    def handle_save_market_data(self, command: SaveMarketDataCommand) -> MarketData:
        """处理保存市场数据命令"""
        data = MarketData(
            symbol=command.symbol,
            asset_type=AssetType(command.asset_type),
            trade_date=command.trade_date,
            open=command.open,
            high=command.high,
            low=command.low,
            close=command.close,
            volume=command.volume,
            amount=command.amount,
            data_source=DataSource(command.data_source),
        )
        return self._data_repo.save(data)

    def handle_save_symbol(self, command: SaveSymbolCommand) -> Symbol:
        """处理保存标的命令"""
        symbol = Symbol(
            symbol=command.symbol,
            name=command.name,
            asset_type=AssetType(command.asset_type),
            exchange=command.exchange,
            list_date=command.list_date,
            delist_date=command.delist_date,
        )
        return self._symbol_repo.save(symbol)

    def handle_batch_save_market_data(self, command: BatchSaveMarketDataCommand) -> list[MarketData]:
        """处理批量保存市场数据命令"""
        results = []
        for data_cmd in command.data_list:
            result = self.handle_save_market_data(data_cmd)
            results.append(result)
        return results
