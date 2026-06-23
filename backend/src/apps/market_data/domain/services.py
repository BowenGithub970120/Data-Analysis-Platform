"""市场数据上下文 - 领域服务"""

from datetime import date

from .entities import MarketData
from .repositories import MarketDataRepository, SymbolRepository


class MarketDataService:
    """市场数据服务"""

    def __init__(self, data_repo: MarketDataRepository, symbol_repo: SymbolRepository):
        self._data_repo = data_repo
        self._symbol_repo = symbol_repo

    def validate_data(self, data: MarketData) -> bool:
        """验证市场数据"""
        if not data.symbol:
            return False
        if data.trade_date > date.today():
            return False
        if data.close <= 0:
            return False
        return not data.high < data.low

    def calculate_indicators(self, data: MarketData) -> dict:
        """计算技术指标"""
        return {
            "change": data.change,
            "change_rate": data.change_rate,
            "is_up": data.is_up,
            "mid_price": (data.high + data.low) / 2,
        }

    def get_latest_price(self, symbol: str) -> float | None:
        """获取最新价格"""
        today = date.today()
        start = date(today.year - 1, today.month, today.day)  # 过去一年
        data_list = self._data_repo.list_by_symbol(symbol, start, today, limit=1)
        if data_list:
            return data_list[0].close
        return None

    def get_price_history(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[MarketData]:
        """获取价格历史"""
        return self._data_repo.list_by_symbol(symbol, start_date, end_date)
