"""RabbitMQ 消息队列实现"""

import json
from collections.abc import Callable
from typing import Any

from aio_pika import DeliveryMode, Message, connect_robust
from aio_pika.abc import AbstractChannel, AbstractConnection

from backend.src.shared.core.config import settings


class MessageQueue:
    """
    RabbitMQ 消息队列封装

    提供发布-订阅和点对点消息传递功能。
    """

    def __init__(self, url: str | None = None, exchange_name: str = "art_exchange", queue_prefix: str = "art_queue"):
        self.url = url or settings.RABBITMQ_URL
        self.exchange_name = exchange_name
        self.queue_prefix = queue_prefix
        self._connection: AbstractConnection | None = None
        self._channel: AbstractChannel | None = None
        self._exchange = None

    async def connect(self) -> None:
        """建立连接"""
        self._connection = await connect_robust(self.url)
        self._channel = await self._connection.channel()
        self._exchange = await self._channel.declare_exchange(self.exchange_name, durable=True)

    async def disconnect(self) -> None:
        """断开连接"""
        if self._connection:
            await self._connection.close()

    async def publish(self, routing_key: str, message: dict[str, Any], persistent: bool = True) -> None:
        """
        发布消息

        Args:
            routing_key: 路由键
            message: 消息内容
            persistent: 是否持久化
        """
        if not self._exchange:
            await self.connect()

        msg = Message(
            body=json.dumps(message).encode(),
            delivery_mode=DeliveryMode.PERSISTENT if persistent else DeliveryMode.NOT_PERSISTENT,
        )
        await self._exchange.publish(msg, routing_key=routing_key)

    async def subscribe(self, queue_name: str, callback: Callable[[dict[str, Any]], None]) -> None:
        """
        订阅队列

        Args:
            queue_name: 队列名称
            callback: 消息处理函数
        """
        if not self._channel:
            await self.connect()

        queue = await self._channel.declare_queue(f"{self.queue_prefix}_{queue_name}", durable=True)
        await queue.bind(self._exchange, routing_key=queue_name)

        async with queue.iterator() as queue_iter:
            async for message in queue_iter:
                async with message.process():
                    data = json.loads(message.body.decode())
                    await callback(data)


# 预定义的队列名称常量
class QueueNames:
    """队列名称常量"""

    STRATEGY_CREATED = "strategy.created"
    BACKTEST_REQUESTED = "backtest.requested"
    BACKTEST_COMPLETED = "backtest.completed"
    DATA_FETCHED = "data.fetched"
    ALERT_TRIGGERED = "alert.triggered"
    SIGNAL_GENERATED = "signal.generated"
