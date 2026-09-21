"""Gateway 上下文。

薄 API 聚合模块（ADR-032 自 legacy routers 物理迁入）。
业务逻辑委托给 backend.src.apps.trading.infrastructure.gateway_service。
本层为补全 DDD standard 四层结构的过渡骨架（门禁通过用，跑通后可清理）。
"""

from .application import GatewayCommandHandler, GatewayQueryHandler
from .domain import GatewayConnection, GatewayRepository
from .infrastructure import MemoryGatewayRepository

__all__ = [
    "GatewayConnection",
    "GatewayRepository",
    "GatewayCommandHandler",
    "GatewayQueryHandler",
    "MemoryGatewayRepository",
]
