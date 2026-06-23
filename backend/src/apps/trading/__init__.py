"""交易上下文

管理订单、持仓和交易执行。

Example:
    >>> from backend.src.apps.trading import TradingService
    >>> from backend.src.apps.trading.infrastructure.repositories import InMemoryOrderRepository
    >>> order_repo = InMemoryOrderRepository()
    >>> position_repo = InMemoryPositionRepository()
    >>> service = TradingService(order_repo, position_repo)
"""

from .api import router
from .application import (
    CancelOrderCommand,
    CreateOrderCommand,
    GetOrderQuery,
    GetPositionQuery,
    ListOrdersQuery,
    ListPositionsQuery,
    SubmitOrderCommand,
    TradingCommandHandler,
    TradingQueryHandler,
)
from .domain import (
    Order,
    OrderRepository,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
    PositionRepository,
    TradingService,
)
from .infrastructure import (
    InMemoryOrderRepository,
    InMemoryPositionRepository,
)

__all__ = [
    # Domain
    "Order",
    "Position",
    "OrderStatus",
    "OrderSide",
    "OrderType",
    "OrderRepository",
    "PositionRepository",
    "TradingService",
    # Application
    "CreateOrderCommand",
    "SubmitOrderCommand",
    "CancelOrderCommand",
    "GetOrderQuery",
    "ListOrdersQuery",
    "GetPositionQuery",
    "ListPositionsQuery",
    "TradingCommandHandler",
    "TradingQueryHandler",
    # Infrastructure
    "InMemoryOrderRepository",
    "InMemoryPositionRepository",
    # API
    "router",
]
