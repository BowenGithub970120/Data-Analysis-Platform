"""交易上下文 - 仓储接口"""

from abc import ABC, abstractmethod

from .entities import Order, OrderStatus, Position


class TransactionContext(ABC):
    """事务上下文接口 —— 用于跨仓储的事务协调。

    领域层定义契约，基础设施层负责具体实现（SQLite / PostgreSQL / 内存等）。
    """

    @abstractmethod
    def execute(self, sql: str) -> None:
        """执行 SQL 语句（用于 BEGIN 等事务控制语句）。"""
        ...

    @abstractmethod
    def commit(self) -> None:
        """提交事务。"""
        ...

    @abstractmethod
    def rollback(self) -> None:
        """回滚事务。"""
        ...


class OrderRepository(ABC):
    """订单仓储接口"""

    @abstractmethod
    def save(self, order: Order, conn: TransactionContext | None = None) -> Order:
        raise NotImplementedError()

    @abstractmethod
    def get_by_id(self, order_id: int) -> Order | None:
        raise NotImplementedError()

    @abstractmethod
    def list_by_symbol(self, symbol: str, status: OrderStatus | None = None) -> list[Order]:
        raise NotImplementedError()

    @abstractmethod
    def list_active(self) -> list[Order]:
        raise NotImplementedError()


class PositionRepository(ABC):
    """持仓仓储接口"""

    @abstractmethod
    def save(self, position: Position, conn: TransactionContext | None = None) -> Position:
        raise NotImplementedError()

    @abstractmethod
    def get_by_symbol(self, symbol: str, conn: TransactionContext | None = None) -> Position | None:
        raise NotImplementedError()

    @abstractmethod
    def list_all(self) -> list[Position]:
        raise NotImplementedError()
