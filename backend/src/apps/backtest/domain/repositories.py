"""回测交易上下文 - 仓储层"""

from abc import ABC, abstractmethod

from .entities import Backtest, BacktestStatus, Order


class BacktestRepository(ABC):
    """回测仓储抽象接口"""

    @abstractmethod
    def save(self, backtest: Backtest) -> Backtest:
        """保存回测"""
        ...

    @abstractmethod
    def get_by_id(self, backtest_id: int) -> Backtest | None:
        """根据ID获取回测"""
        ...

    @abstractmethod
    def list(
        self,
        page: int = 1,
        page_size: int = 20,
        strategy_id: int | None = None,
        status: BacktestStatus | None = None,
    ) -> tuple[list[Backtest], int]:
        """分页查询回测列表"""
        ...

    @abstractmethod
    def delete(self, backtest_id: int) -> bool:
        """删除回测"""
        ...

    @abstractmethod
    def update_status(self, backtest_id: int, status: BacktestStatus) -> bool:
        """更新回测状态"""
        ...


class OrderRepository(ABC):
    """订单仓储抽象接口"""

    @abstractmethod
    def save(self, order: Order) -> Order:
        """保存订单"""
        ...

    @abstractmethod
    def get_by_id(self, order_id: int) -> Order | None:
        """根据ID获取订单"""
        ...

    @abstractmethod
    def list_by_backtest(
        self,
        backtest_id: int,
        page: int = 1,
        page_size: int = 50,
        stock_code: str | None = None,
    ) -> tuple[list[Order], int]:
        """查询回测关联的订单列表"""
        ...


# ---------------------------------------------------------------------------
# 内存实现（开发/测试用）
# ---------------------------------------------------------------------------


class InMemoryBacktestRepository(BacktestRepository):
    """内存回测仓储（开发测试用）"""

    def __init__(self):
        self._store: dict[int, Backtest] = {}
        self._next_id = 1

    def save(self, backtest: Backtest) -> Backtest:
        if backtest.id is None:
            backtest.id = self._next_id
            self._next_id += 1
        self._store[backtest.id] = backtest
        return backtest

    def get_by_id(self, backtest_id: int) -> Backtest | None:
        return self._store.get(backtest_id)

    def list(
        self,
        page: int = 1,
        page_size: int = 20,
        strategy_id: int | None = None,
        status: BacktestStatus | None = None,
    ) -> tuple[list[Backtest], int]:
        items = list(self._store.values())
        if strategy_id is not None:
            items = [b for b in items if b.strategy_id == strategy_id]
        if status is not None:
            items = [b for b in items if b.status == status]

        total = len(items)
        start = (page - 1) * page_size
        end = start + page_size
        return items[start:end], total

    def delete(self, backtest_id: int) -> bool:
        return self._store.pop(backtest_id, None) is not None

    def update_status(self, backtest_id: int, status: BacktestStatus) -> bool:
        backtest = self._store.get(backtest_id)
        if backtest is None:
            return False
        backtest.status = status
        return True


class InMemoryOrderRepository(OrderRepository):
    """内存订单仓储（开发测试用）"""

    def __init__(self):
        self._store: dict[int, Order] = {}
        self._next_id = 1

    def save(self, order: Order) -> Order:
        if order.id is None:
            order.id = self._next_id
            self._next_id += 1
        self._store[order.id] = order
        return order

    def get_by_id(self, order_id: int) -> Order | None:
        return self._store.get(order_id)

    def list_by_backtest(
        self,
        backtest_id: int,
        page: int = 1,
        page_size: int = 50,
        stock_code: str | None = None,
    ) -> tuple[list[Order], int]:
        items = [o for o in self._store.values() if o.backtest_id == backtest_id]
        if stock_code:
            items = [o for o in items if o.stock_code == stock_code]

        total = len(items)
        start = (page - 1) * page_size
        end = start + page_size
        return items[start:end], total
