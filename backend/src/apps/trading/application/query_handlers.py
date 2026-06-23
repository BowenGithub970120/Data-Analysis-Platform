"""交易上下文 - 查询处理器"""

from ..domain.entities import Order, OrderStatus, Position
from ..domain.repositories import OrderRepository, PositionRepository
from ..domain.services import TradingService
from .queries import (
    GetOrderQuery,
    GetPositionQuery,
    ListOrdersQuery,
    ListPositionsQuery,
)


class TradingQueryHandler:
    """交易查询处理器"""

    def __init__(self, order_repo: OrderRepository, position_repo: PositionRepository):
        self._order_repo = order_repo
        self._position_repo = position_repo
        self._service = TradingService(order_repo, position_repo)

    def handle_get_order(self, query: GetOrderQuery) -> Order | None:
        """处理获取订单"""
        return self._order_repo.get_by_id(query.order_id)

    def handle_list_orders(self, query: ListOrdersQuery) -> list[Order]:
        """处理获取订单列表"""
        if query.symbol:
            status = OrderStatus(query.status) if query.status else None
            return self._order_repo.list_by_symbol(query.symbol, status)
        return self._order_repo.list_active()

    def handle_get_position(self, query: GetPositionQuery) -> Position | None:
        """处理获取持仓"""
        return self._service.get_position(query.symbol)

    def handle_list_positions(self, query: ListPositionsQuery) -> list[Position]:
        """处理获取持仓列表"""
        return self._service.get_all_positions()
