"""交易上下文 - 基础设施层（简化实现）"""

import sqlite3

from ..domain.entities import Order, OrderStatus, Position
from ..domain.repositories import OrderRepository, PositionRepository, TransactionContext


class SqliteTransactionContext(TransactionContext):
    """SQLite 事务上下文实现。"""

    def __init__(self, db_path: str):
        self._conn = sqlite3.connect(db_path)
        self._in_transaction = False

    def execute(self, sql: str) -> None:
        self._conn.execute(sql)

    def commit(self) -> None:
        self._conn.commit()
        self._in_transaction = False

    def rollback(self) -> None:
        self._conn.rollback()
        self._in_transaction = False


class InMemoryOrderRepository(OrderRepository):
    """内存版订单仓储"""

    def __init__(self):
        self._orders: list[Order] = []
        self._id_counter = 1

    def save(self, order: Order, conn: TransactionContext | None = None) -> Order:
        if order.id is None:
            order.id = self._id_counter
            self._id_counter += 1
            self._orders.append(order)
        else:
            # 更新现有订单
            for i, o in enumerate(self._orders):
                if o.id == order.id:
                    self._orders[i] = order
                    break
            else:
                # 如果没找到，添加到列表
                self._orders.append(order)
        return order

    def get_by_id(self, order_id: int) -> Order | None:
        for order in self._orders:
            if order.id == order_id:
                return order
        return None

    def list_by_symbol(self, symbol: str, status: OrderStatus | None = None) -> list[Order]:
        result = [o for o in self._orders if o.symbol == symbol]
        if status:
            result = [o for o in result if o.status == status]
        return result

    def list_active(self) -> list[Order]:
        return [o for o in self._orders if not o.is_completed]


class InMemoryPositionRepository(PositionRepository):
    """内存版持仓仓储"""

    def __init__(self):
        self._positions: list[Position] = []

    def save(self, position: Position, conn: TransactionContext | None = None) -> Position:
        existing = self.get_by_symbol(position.symbol)
        if existing:
            self._positions.remove(existing)
        self._positions.append(position)
        return position

    def get_by_symbol(self, symbol: str, conn: TransactionContext | None = None) -> Position | None:
        for p in self._positions:
            if p.symbol == symbol:
                return p
        return None

    def list_all(self) -> list[Position]:
        return [p for p in self._positions if p.quantity > 0]
