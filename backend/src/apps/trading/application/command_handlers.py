"""交易上下文 - 命令处理器"""

from ..domain.entities import Order, OrderSide, OrderType
from ..domain.repositories import OrderRepository, PositionRepository
from ..domain.services import TradingService
from .commands import CancelOrderCommand, CreateOrderCommand, SubmitOrderCommand


class TradingCommandHandler:
    """交易命令处理器"""

    def __init__(self, order_repo: OrderRepository, position_repo: PositionRepository):
        self._order_repo = order_repo
        self._position_repo = position_repo
        self._service = TradingService(order_repo, position_repo)

    def handle_create_order(self, command: CreateOrderCommand) -> Order:
        """处理创建订单"""
        return self._service.create_order(
            symbol=command.symbol,
            side=OrderSide(command.side),
            order_type=OrderType(command.order_type),
            quantity=command.quantity,
            price=command.price,
        )

    def handle_submit_order(self, command: SubmitOrderCommand) -> Order | None:
        """处理提交订单"""
        order = self._order_repo.get_by_id(command.order_id)
        if order is None:
            return None
        return self._service.submit_order(order)

    def handle_cancel_order(self, command: CancelOrderCommand) -> Order | None:
        """处理取消订单"""
        order = self._order_repo.get_by_id(command.order_id)
        if order is None:
            return None
        return self._service.cancel_order(order)
