"""策略研究上下文 - 查询处理器"""

from ..domain.entities import Strategy
from ..infrastructure.repositories import StrategyRepository
from .queries import (
    GetStrategyQuery,
    ListStrategiesQuery,
    SearchStrategiesQuery,
)


class StrategyQueryHandler:
    """策略查询处理器"""

    def __init__(self, repository: StrategyRepository):
        self._repository = repository

    def handle_get_strategy(self, query: GetStrategyQuery) -> Strategy | None:
        """处理获取单个策略查询"""
        return self._repository.get_by_id(query.strategy_id)

    def handle_list_strategies(self, query: ListStrategiesQuery) -> tuple[list[Strategy], int]:
        """处理获取策略列表查询"""
        strategies = self._repository.list_all(
            page=query.page,
            page_size=query.page_size,
            status=query.status,
            strategy_type=query.strategy_type,
            created_by=query.created_by,
        )
        total = self._repository.count(
            status=query.status,
            strategy_type=query.strategy_type,
            created_by=query.created_by,
        )
        return strategies, total

    def handle_search_strategies(self, query: SearchStrategiesQuery) -> list[Strategy]:
        """处理搜索策略查询"""
        return self._repository.search(
            keyword=query.keyword,
            page=query.page,
            page_size=query.page_size,
        )
