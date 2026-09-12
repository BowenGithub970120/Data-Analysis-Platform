"""
order_manager.py
================
订单数据模型与生命周期状态机。

订单状态机：
  created → pending → (filled | partially_filled | cancelled | rejected)

订单类型：market / limit / stop
订单方向：buy / sell
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class OrderStatus(str, Enum):
    CREATED = "created"
    PENDING = "pending"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class OrderType(str, Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"


class OrderSide(str, Enum):
    BUY = "buy"
    SELL = "sell"


@dataclass
class Order:
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: float
    price: float | None = None  # limit/stop 价格，market 为 None
    stop_price: float | None = None  # stop 单触发价格

    # 系统字段（自动填充）
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    account_id: str = ""
    status: OrderStatus = OrderStatus.CREATED
    filled_qty: float = 0.0
    avg_fill_price: float = 0.0
    commission: float = 0.0
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    filled_at: datetime | None = None
    reject_reason: str | None = None
    realized_pnl: float = 0.0
    # 业务幂等号（客户端提供；同一 account 内唯一，防止重复下单）
    biz_req_no: str | None = None

    @property
    def remaining_qty(self) -> float:
        return self.quantity - self.filled_qty

    @property
    def is_active(self) -> bool:
        return self.status in (OrderStatus.CREATED, OrderStatus.PENDING, OrderStatus.PARTIALLY_FILLED)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "account_id": self.account_id,
            "symbol": self.symbol,
            "side": self.side.value,
            "order_type": self.order_type.value,
            "quantity": self.quantity,
            "price": self.price,
            "stop_price": self.stop_price,
            "status": self.status.value,
            "filled_qty": self.filled_qty,
            "avg_fill_price": self.avg_fill_price,
            "commission": self.commission,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "filled_at": self.filled_at.isoformat() if self.filled_at else None,
            "reject_reason": self.reject_reason,
            "realized_pnl": self.realized_pnl,
            "biz_req_no": self.biz_req_no,
        }


class OrderManager:
    """订单生命周期管理器（内存版，不持久化）"""

    def __init__(self):
        self._orders: dict[str, Order] = {}

    def create_order(
        self,
        account_id: str,
        symbol: str,
        side: OrderSide,
        order_type: OrderType,
        quantity: float,
        price: float | None = None,
        stop_price: float | None = None,
    ) -> Order:
        if quantity <= 0:
            raise ValueError("quantity 必须大于 0")
        if order_type == OrderType.LIMIT and price is None:
            raise ValueError("限价单必须指定 price")
        if order_type == OrderType.STOP and stop_price is None:
            raise ValueError("止损单必须指定 stop_price")

        order = Order(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
            account_id=account_id,
            status=OrderStatus.PENDING,
        )
        self._orders[order.id] = order
        return order

    def get_order(self, order_id: str) -> Order | None:
        return self._orders.get(order_id)

    def list_orders(self, account_id: str, status: OrderStatus | None = None) -> list[Order]:
        orders = [o for o in self._orders.values() if o.account_id == account_id]
        if status:
            orders = [o for o in orders if o.status == status]
        return sorted(orders, key=lambda o: o.created_at, reverse=True)

    def cancel_order(self, order_id: str) -> Order | None:
        order = self._orders.get(order_id)
        if order and order.is_active:
            order.status = OrderStatus.CANCELLED
            order.updated_at = datetime.now(timezone.utc)
            return order
        return None

    def fill_order(
        self,
        order_id: str,
        fill_qty: float,
        fill_price: float,
        commission: float = 0.0,
    ) -> Order | None:
        """
        成交回调：更新订单状态。
        fill_qty 为本次成交数量，支持部分成交。
        """
        order = self._orders.get(order_id)
        if not order or not order.is_active:
            return None

        # 加权平均成交价
        total_filled = order.filled_qty + fill_qty
        if total_filled > 0:
            order.avg_fill_price = (order.avg_fill_price * order.filled_qty + fill_price * fill_qty) / total_filled

        order.filled_qty = total_filled
        order.commission += commission
        order.updated_at = datetime.now(timezone.utc)

        if order.filled_qty >= order.quantity - 1e-8:
            order.status = OrderStatus.FILLED
            order.filled_at = datetime.now(timezone.utc)
        else:
            order.status = OrderStatus.PARTIALLY_FILLED

        return order

    def reject_order(self, order_id: str, reason: str) -> Order | None:
        order = self._orders.get(order_id)
        if order and order.is_active:
            order.status = OrderStatus.REJECTED
            order.reject_reason = reason
            order.updated_at = datetime.now(timezone.utc)
            return order
        return None
