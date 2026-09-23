import logging

logger = logging.getLogger(__name__)

"""
进程内事件总线

提供同步/异步事件分发机制，用于模块间松耦合通信。

设计原则：
- 进程内优先（适合模块化单体），接口兼容未来消息队列迁移
- 线程安全（threading.Lock 用于同步分发）
- 异步安全（asyncio 用于异步分发）
- 自动注入 request_id（从 contextvars 读取）
- Prometheus 指标集成

用法：
    from backend.src.shared.core.events import event_bus, DomainEvent, EventType

    # 同步 handler
    def on_event(event: DomainEvent):
        logger.info(event)

    # 异步 handler
    async def on_event_async(event: DomainEvent):
        await notify(event)

    event_bus.subscribe(EventType.BACKTEST_COMPLETED, on_event)
    event_bus.subscribe(EventType.BACKTEST_COMPLETED, on_event_async)

    event_bus.publish(DomainEvent(
        type=EventType.BACKTEST_COMPLETED,
        aggregate_id="bt-001",
        payload={"return": 0.15},
    ))
"""

import asyncio
import logging
from collections.abc import Callable
from threading import Lock
from typing import Any

from prometheus_client import Counter, Gauge

from backend.src.shared.core.events.models import DomainEvent, EventType

logger = logging.getLogger(__name__)

# ── Prometheus 指标 ──────────────────────────────────────────────────────────────

EVENTS_PUBLISHED = Counter(
    "event_bus_published_total",
    "Total events published",
    ["event_type"],
)

EVENTS_HANDLED = Counter(
    "event_bus_handled_total",
    "Total events handled",
    ["event_type", "status"],
)

EVENTS_HANDLERS = Gauge(
    "event_bus_handlers",
    "Number of registered event handlers",
    ["event_type"],
)

HANDLER_ERRORS = Counter(
    "event_bus_handler_errors_total",
    "Event handler errors",
    ["event_type", "handler_name"],
)


class EventBus:
    """
    进程内事件总线（线程安全 + 异步安全）。

    支持同步和异步 handler 混合注册。publish() 会同步执行所有 handler，
    apublish() 会异步执行所有 handler。

    Handler 签名：
        def handler(event: DomainEvent) -> None
        async def async_handler(event: DomainEvent) -> None

    错误处理策略：
        - 单个 handler 错误不阻断其他 handler
        - 错误自动记录日志和 Prometheus 指标
    """

    def __init__(self) -> None:
        # {event_type: [handler, ...]}
        self._handlers: dict[EventType, list[Callable]] = {}
        self._lock = Lock()
        self._handler_names: dict[EventType, list[str]] = {}

    # ── 注册 / 注销 ────────────────────────────────────────────────────────

    def subscribe(self, event_type: EventType, handler: Callable) -> None:
        """订阅事件（支持同步和异步 handler）。

        Args:
            event_type: 事件类型
            handler: 事件处理函数（同步或异步均可）
        """
        with self._lock:
            if event_type not in self._handlers:
                self._handlers[event_type] = []
                self._handler_names[event_type] = []

            handler_name = getattr(handler, "__qualname__", getattr(handler, "__name__", str(handler)))
            self._handlers[event_type].append(handler)
            self._handler_names[event_type].append(handler_name)

        EVENTS_HANDLERS.labels(event_type=event_type).set(len(self._handlers[event_type]))
        logger.debug(f"[EventBus] 订阅: {event_type.value} ← {handler_name}")

    def unsubscribe(self, event_type: EventType, handler: Callable) -> None:
        """取消订阅事件。"""
        with self._lock:
            handlers = self._handlers.get(event_type, [])
            if handler in handlers:
                handlers.remove(handler)
                self._handler_names.get(event_type, []).remove(
                    getattr(handler, "__qualname__", getattr(handler, "__name__", str(handler)))
                )

        count = len(self._handlers.get(event_type, []))
        EVENTS_HANDLERS.labels(event_type=event_type).set(count)
        logger.debug(f"[EventBus] 取消订阅: {event_type.value}")

    # ── 发布（同步） ──────────────────────────────────────────────────────

    def publish(self, event: DomainEvent) -> None:
        """同步发布事件（按注册顺序执行所有 handler）。

        同步 handler 直接调用，异步 handler 会被忽略（使用 apublish 调用异步 handler）。
        """
        self._inject_request_id(event)
        EVENTS_PUBLISHED.labels(event_type=event.type).inc()
        logger.debug(f"[EventBus] 发布: {event}")

        handlers = list(self._handlers.get(event.type, []))
        for handler in handlers:
            self._call_handler_sync(handler, event)

    def _call_handler_sync(self, handler: Callable, event: DomainEvent) -> None:
        """安全调用同步 handler。"""
        handler_name = getattr(handler, "__qualname__", str(handler))
        try:
            if asyncio.iscoroutinefunction(handler):
                # 同步发布时跳过异步 handler（需用 apublish）
                return
            handler(event)
            EVENTS_HANDLED.labels(event_type=event.type, status="success").inc()
        except Exception as e:
            HANDLER_ERRORS.labels(event_type=event.type, handler_name=handler_name).inc()
            EVENTS_HANDLED.labels(event_type=event.type, status="error").inc()
            logger.error(
                f"[EventBus] Handler 错误: {handler_name} 处理 {event.type.value} 失败: {e}",
                exc_info=True,
            )

    # ── 发布（异步） ──────────────────────────────────────────────────────

    async def apublish(self, event: DomainEvent) -> None:
        """异步发布事件（支持同步和异步 handler 混合）。

        异步 handler 用 await 调用，同步 handler 用 asyncio.to_thread 调用。
        """
        self._inject_request_id(event)
        EVENTS_PUBLISHED.labels(event_type=event.type).inc()
        logger.debug(f"[EventBus] 异步发布: {event}")

        handlers = list(self._handlers.get(event.type, []))
        for handler in handlers:
            await self._call_handler_async(handler, event)

    async def _call_handler_async(self, handler: Callable, event: DomainEvent) -> None:
        """安全调用 handler（自动判断同步/异步）。"""
        handler_name = getattr(handler, "__qualname__", str(handler))
        try:
            if asyncio.iscoroutinefunction(handler):
                await handler(event)
            else:
                # 同步 handler 在线程池中执行，避免阻塞事件循环
                loop = asyncio.get_running_loop()
                await loop.run_in_executor(None, handler, event)
            EVENTS_HANDLED.labels(event_type=event.type, status="success").inc()
        except Exception as e:
            HANDLER_ERRORS.labels(event_type=event.type, handler_name=handler_name).inc()
            EVENTS_HANDLED.labels(event_type=event.type, status="error").inc()
            logger.error(
                f"[EventBus] Handler 错误: {handler_name} 处理 {event.type.value} 失败: {e}",
                exc_info=True,
            )

    # ── 辅助方法 ──────────────────────────────────────────────────────────

    def _inject_request_id(self, event: DomainEvent) -> None:
        """自动注入当前请求的 request_id。"""
        if not event.request_id:
            try:
                from backend.src.shared.core.middleware.request_id import get_request_id

                event.request_id = get_request_id()
            except Exception as _exc:
                logger.exception("Suppressed error in event_bus")
                pass

    def get_handler_count(self, event_type: EventType) -> int:
        """获取事件的 handler 数量。"""
        return len(self._handlers.get(event_type, []))

    def get_stats(self) -> dict[str, Any]:
        """获取事件总线统计信息。"""
        return {
            "registered_types": len(self._handlers),
            "handlers_by_type": {et.value: len(hs) for et, hs in self._handlers.items()},
        }

    def clear(self) -> None:
        """清除所有订阅（主要用于测试）。"""
        with self._lock:
            self._handlers.clear()
            self._handler_names.clear()
        logger.info("[EventBus] 已清除所有订阅")


# ── 全局事件总线单例 ──────────────────────────────────────────────────────────
event_bus = EventBus()
