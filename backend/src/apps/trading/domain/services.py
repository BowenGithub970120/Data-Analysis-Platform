"""交易上下文 - 领域服务"""

import sqlite3
from collections.abc import Callable

from .entities import Order, OrderSide, OrderStatus, OrderType, Position
from .repositories import OrderRepository, PositionRepository


class _TransactionConnection:
    """事务连接包装器，兼容内存和数据库实现。"""

    def __init__(self, db_path: str | None = None):
        self._conn = sqlite3.connect(db_path) if db_path else None
        self._in_transaction = False

    def execute(self, sql: str) -> None:
        if self._conn:
            self._conn.execute(sql)

    def commit(self) -> None:
        if self._conn:
            self._conn.commit()
        self._in_transaction = False

    def rollback(self) -> None:
        if self._conn:
            self._conn.rollback()
        self._in_transaction = False


class TradingService:
    """交易服务"""

    def __init__(
        self,
        order_repo: OrderRepository,
        position_repo: PositionRepository,
        get_connection: Callable[[], _TransactionConnection] | None = None,
    ):
        self._order_repo = order_repo
        self._position_repo = position_repo
        self._get_connection_fn = get_connection

    def _get_connection(self) -> _TransactionConnection:
        """获取事务连接"""
        if self._get_connection_fn:
            return self._get_connection_fn()
        return _TransactionConnection()

    def create_order(
        self,
        symbol: str,
        side: OrderSide,
        order_type: OrderType,
        quantity: int,
        price: float = 0.0,
    ) -> Order:
        """创建订单"""
        order = Order(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            status=OrderStatus.PENDING,
        )
        return self._order_repo.save(order)

    def submit_order(self, order: Order) -> Order:
        """提交订单"""
        order.submit()
        return self._order_repo.save(order)

    def fill_order(self, order: Order, quantity: int, price: float) -> Order:
        """成交订单（事务保护：订单保存与持仓更新在同一事务中）"""
        conn = self._get_connection()
        try:
            conn.execute("BEGIN")
            order.fill(quantity, price)
            self._order_repo.save(order, conn)

            # 更新持仓
            position = self._position_repo.get_by_symbol(order.symbol, conn)
            if position is None:
                position = Position(symbol=order.symbol)

            if order.side == OrderSide.BUY:
                # 买入：增加持仓
                total_cost = position.cost + quantity * price
                position.quantity += quantity
                position.avg_cost = total_cost / position.quantity if position.quantity > 0 else 0
            else:
                # 卖出：减少持仓
                position.quantity -= quantity
                if position.quantity == 0:
                    position.avg_cost = 0

            self._position_repo.save(position, conn)
            conn.commit()
            return order
        except Exception:
            conn.rollback()
            raise

    def cancel_order(self, order: Order) -> Order:
        """取消订单"""
        order.cancel()
        return self._order_repo.save(order)

    def get_position(self, symbol: str) -> Position | None:
        """获取持仓"""
        return self._position_repo.get_by_symbol(symbol)

    def get_all_positions(self) -> list[Position]:
        """获取所有持仓"""
        return self._position_repo.list_all()
