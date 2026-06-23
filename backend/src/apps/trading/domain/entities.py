"""交易上下文 - 领域实体"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class OrderStatus(Enum):
    """订单状态"""

    PENDING = "pending"
    SUBMITTED = "submitted"
    PARTIAL_FILLED = "partial_filled"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class OrderSide(Enum):
    """订单方向"""

    BUY = "buy"
    SELL = "sell"


class OrderType(Enum):
    """订单类型"""

    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"
    STOP_LIMIT = "stop_limit"


@dataclass
class Order:
    """
    订单聚合根

    Attributes:
        id: 订单ID
        symbol: 标的代码
        side: 买卖方向
        order_type: 订单类型
        price: 价格
        quantity: 数量
        filled_quantity: 成交数量
        status: 订单状态
        created_at: 创建时间
        updated_at: 更新时间
    """

    id: int | None = None
    symbol: str = ""
    side: OrderSide = OrderSide.BUY
    order_type: OrderType = OrderType.MARKET
    price: float = 0.0
    quantity: int = 0
    filled_quantity: int = 0
    status: OrderStatus = OrderStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    @property
    def remaining_quantity(self) -> int:
        """剩余数量"""
        return self.quantity - self.filled_quantity

    @property
    def is_completed(self) -> bool:
        """是否完成"""
        return self.status in (OrderStatus.FILLED, OrderStatus.CANCELLED, OrderStatus.REJECTED)

    def submit(self) -> None:
        """提交订单"""
        self.status = OrderStatus.SUBMITTED
        self.updated_at = datetime.now()

    def fill(self, quantity: int, price: float) -> None:
        """成交"""
        self.filled_quantity += quantity
        self.price = price
        self.updated_at = datetime.now()
        if self.filled_quantity >= self.quantity:
            self.status = OrderStatus.FILLED
        else:
            self.status = OrderStatus.PARTIAL_FILLED

    def cancel(self) -> None:
        """取消订单"""
        if not self.is_completed:
            self.status = OrderStatus.CANCELLED
            self.updated_at = datetime.now()

    def reject(self, reason: str) -> None:
        """拒绝订单"""
        self.status = OrderStatus.REJECTED
        self.updated_at = datetime.now()

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "symbol": self.symbol,
            "side": self.side.value,
            "order_type": self.order_type.value,
            "price": self.price,
            "quantity": self.quantity,
            "filled_quantity": self.filled_quantity,
            "remaining_quantity": self.remaining_quantity,
            "status": self.status.value,
            "is_completed": self.is_completed,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


@dataclass
class Position:
    """
    持仓实体

    Attributes:
        symbol: 标的代码
        quantity: 持仓数量
        avg_cost: 平均成本
        current_price: 当前价格
    """

    symbol: str = ""
    quantity: int = 0
    avg_cost: float = 0.0
    current_price: float = 0.0

    @property
    def market_value(self) -> float:
        """市值"""
        return self.quantity * self.current_price

    @property
    def cost(self) -> float:
        """成本"""
        return self.quantity * self.avg_cost

    @property
    def unrealized_pnl(self) -> float:
        """浮动盈亏"""
        return self.market_value - self.cost

    @property
    def unrealized_pnl_rate(self) -> float:
        """浮动盈亏率"""
        if self.cost == 0:
            return 0.0
        return self.unrealized_pnl / self.cost
