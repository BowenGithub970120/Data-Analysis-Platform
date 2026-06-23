"""交易上下文 - CQRS 命令"""

from dataclasses import dataclass


@dataclass
class CreateOrderCommand:
    """创建订单命令"""

    symbol: str
    side: str
    order_type: str
    quantity: int
    price: float = 0.0


@dataclass
class SubmitOrderCommand:
    """提交订单命令"""

    order_id: int


@dataclass
class CancelOrderCommand:
    """取消订单命令"""

    order_id: int
