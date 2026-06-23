"""交易上下文 - 仓储接口"""

from abc import ABC, abstractmethod

from .entities import Order, OrderStatus, Position


class OrderRepository(ABC):
    """订单仓储接口"""

    @abstractmethod
    def save(self, order: Order) -> Order:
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
    def save(self, position: Position) -> Position:
        raise NotImplementedError()

    @abstractmethod
    def get_by_symbol(self, symbol: str) -> Position | None:
        raise NotImplementedError()

    @abstractmethod
    def list_all(self) -> list[Position]:
        raise NotImplementedError()
