"""交易上下文 - 命令处理器"""

from ..domain.entities import Order, OrderSide, OrderType
from ..domain.repositories import OrderRepository, PositionRepository
from ..domain.services import TradingService
from ..infrastructure.exchange_service import ExchangeService
from .commands import (
    AddExchangeAccountCommand,
    CancelOrderCommand,
    CreateOrderCommand,
    DeleteExchangeAccountCommand,
    PlaceExchangeOrderCommand,
    SubmitOrderCommand,
    TestExchangeConnectionCommand,
)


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


# ── 交易所账户命令处理器 ─────────────────────────────


class ExchangeCommandHandler:
    """交易所命令处理器

    编排交易所账户管理用例，委托给基础设施层的 ExchangeService。
    依赖方向：application → infrastructure（通过具体服务实现，后续可抽象为接口）
    """

    def __init__(self, exchange_service: ExchangeService | None = None):
        self._svc = exchange_service or ExchangeService()

    async def handle_add_account(self, cmd: AddExchangeAccountCommand) -> dict:
        """处理添加交易所账户"""
        payload = {
            "exchange_id": cmd.exchange_id,
            "api_key": cmd.api_key,
            "secret": cmd.secret,
            "passphrase": cmd.passphrase,
            "label": cmd.label,
            "is_testnet": cmd.is_testnet,
            "config_json": cmd.config_json,
        }
        return await self._svc.add_account(cmd.user_id, payload)

    async def handle_delete_account(self, cmd: DeleteExchangeAccountCommand) -> dict:
        """处理删除交易所账户"""
        return await self._svc.delete_account(cmd.user_id, cmd.account_id)

    async def handle_test_connection(self, cmd: TestExchangeConnectionCommand) -> dict:
        """处理测试交易所连接"""
        return await self._svc.test_connection(cmd.user_id, cmd.account_id)

    async def handle_place_order(self, cmd: PlaceExchangeOrderCommand) -> dict:
        """处理交易所下单"""
        return await self._svc.place_order(cmd.user_id, cmd.payload)
