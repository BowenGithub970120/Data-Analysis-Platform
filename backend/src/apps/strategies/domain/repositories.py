"""策略研究上下文 - 仓储接口"""

from abc import ABC, abstractmethod

from .entities import Factor, Signal, Strategy


class StrategyRepository(ABC):
    """策略仓储接口"""

    @abstractmethod
    def save(self, strategy: Strategy) -> Strategy:
        raise NotImplementedError()

    @abstractmethod
    def get_by_id(self, strategy_id: int) -> Strategy | None:
        raise NotImplementedError()

    @abstractmethod
    def find_by_status(self, status: str) -> list[Strategy]:
        raise NotImplementedError()

    @abstractmethod
    def list_all(self) -> list[Strategy]:
        raise NotImplementedError()


class FactorRepository(ABC):
    """因子仓储接口"""

    @abstractmethod
    def save(self, factor: Factor) -> Factor:
        raise NotImplementedError()

    @abstractmethod
    def get_by_id(self, factor_id: int) -> Factor | None:
        raise NotImplementedError()

    @abstractmethod
    def list_by_category(self, category: str) -> list[Factor]:
        raise NotImplementedError()


class SignalRepository(ABC):
    """信号仓储接口"""

    @abstractmethod
    def save(self, signal: Signal) -> Signal:
        raise NotImplementedError()

    @abstractmethod
    def list_by_strategy(self, strategy_id: int) -> list[Signal]:
        raise NotImplementedError()

    @abstractmethod
    def list_recent(self, limit: int = 100) -> list[Signal]:
        raise NotImplementedError()
