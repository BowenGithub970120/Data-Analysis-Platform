import logging

logger = logging.getLogger(__name__)

"""跨上下文领域事件基类和事件总线

.. deprecated::
    后端事件总线的单一真相源为 :mod:`backend.core.events`（见 ADR-025 / ADR-026）。
    本模块保留为遗留兼容层：仅被内存收集器（StrategyCreated / SignalGenerated 经
    ``self._events`` 收集，不经总线分发）与少数测试引用。新代码一律使用
    ``backend.core.events``（EventType 枚举键 + payload 字典）。待相关测试迁移完成后
    可整体废弃本模块——请勿在新代码中新增对 subscribe_event / publish_event 的依赖。
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4


@dataclass
class DomainEvent:
    """领域事件基类"""

    event_id: UUID = field(default_factory=uuid4)
    occurred_on: datetime = field(default_factory=datetime.now)

    @property
    def event_type(self) -> str:
        """事件类型名称"""
        return self.__class__.__name__

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "event_id": str(self.event_id),
            "event_type": self.event_type,
            "occurred_on": self.occurred_on.isoformat(),
        }


class EventBus:
    """
    事件总线

    用于发布-订阅领域事件，支持跨限界上下文的事件传播。

    Example:
        >>> event_bus = EventBus()
        >>> event_bus.subscribe(UserCreated, handle_user_created)
        >>> event_bus.publish(UserCreated(user_id=1, name="Test"))
    """

    def __init__(self):
        self._subscribers: dict[str, list[Callable]] = {}

    def subscribe(self, event_type: type[DomainEvent], handler: Callable) -> None:
        """订阅事件

        Args:
            event_type: 事件类型
            handler: 事件处理器函数
        """
        type_name = event_type.__name__
        if type_name not in self._subscribers:
            self._subscribers[type_name] = []
        self._subscribers[type_name].append(handler)

    def unsubscribe(self, event_type: type[DomainEvent], handler: Callable) -> None:
        """取消订阅

        Args:
            event_type: 事件类型
            handler: 事件处理器函数
        """
        type_name = event_type.__name__
        if type_name in self._subscribers:
            self._subscribers[type_name].remove(handler)

    def publish(self, event: DomainEvent) -> None:
        """发布事件

        Args:
            event: 领域事件实例
        """
        type_name = event.event_type
        handlers = self._subscribers.get(type_name, [])

        for handler in handlers:
            try:
                handler(event)
            except Exception as e:
                # 日志记录错误，但不中断其他处理器
                logger.warning(f"Error handling event {type_name}: {e}")

    def publish_many(self, events: list[DomainEvent]) -> None:
        """批量发布事件"""
        for event in events:
            self.publish(event)


# 全局事件总线实例
_global_event_bus: EventBus | None = None


def get_event_bus() -> EventBus:
    """获取全局事件总线"""
    global _global_event_bus
    if _global_event_bus is None:
        _global_event_bus = EventBus()
    return _global_event_bus


def publish_event(event: DomainEvent) -> None:
    """快捷发布事件函数"""
    get_event_bus().publish(event)


def subscribe_event(event_type: type[DomainEvent], handler: Callable) -> None:
    """快捷订阅事件函数"""
    get_event_bus().subscribe(event_type, handler)
