"""领域事件模块

提供进程内事件总线（EventBus），用于模块间松耦合通信。
接口设计兼容未来迁移到消息队列（RabbitMQ / Kafka）。

核心组件：
- EventBus: 事件总线（同步 + 异步 handler）
- DomainEvent: 领域事件基类
- EventType: 事件类型枚举

用法：
    from backend.src.shared.core.events import event_bus, DomainEvent, EventType

    # 发布事件
    event_bus.publish(DomainEvent(
        type=EventType.BACKTEST_COMPLETED,
        aggregate_id="bt-001",
        payload={"strategy": "MA_Cross", "return": 0.15},
    ))

    # 订阅事件
    def on_backtest_completed(event: DomainEvent):
        logger.info(f"回测完成: {event.aggregate_id}")

    event_bus.subscribe(EventType.BACKTEST_COMPLETED, on_backtest_completed)
"""

import logging

from backend.src.shared.core.events.event_bus import event_bus
from backend.src.shared.core.events.models import DomainEvent, EventType

logger = logging.getLogger(__name__)

__all__ = ["event_bus", "DomainEvent", "EventType"]
