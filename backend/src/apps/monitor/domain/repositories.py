"""监控上下文 - 仓储接口"""

from abc import ABC, abstractmethod
from datetime import datetime

from .entities import Alert, AlertLevel, Metric


class AlertRepository(ABC):
    """告警仓储接口"""

    @abstractmethod
    def save(self, alert: Alert) -> Alert:
        raise NotImplementedError()

    @abstractmethod
    def get_by_id(self, alert_id: int) -> Alert | None:
        raise NotImplementedError()

    @abstractmethod
    def list_active(self) -> list[Alert]:
        raise NotImplementedError()

    @abstractmethod
    def list_by_level(self, level: AlertLevel) -> list[Alert]:
        raise NotImplementedError()

    @abstractmethod
    def list_by_strategy(self, strategy_id: int) -> list[Alert]:
        """按策略ID获取告警列表"""
        raise NotImplementedError()


class MetricRepository(ABC):
    """指标仓储接口"""

    @abstractmethod
    def save(self, metric: Metric) -> Metric:
        raise NotImplementedError()

    @abstractmethod
    def list_by_name(self, name: str, start_time: datetime, end_time: datetime) -> list[Metric]:
        raise NotImplementedError()
