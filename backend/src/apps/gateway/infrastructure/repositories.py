"""Gateway 基础设施层 — 仓储实现（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from ..domain.entities import GatewayConnection
from ..domain.repositories import GatewayRepository


class MemoryGatewayRepository(GatewayRepository):
    """内存网关连接仓储（骨架实现）。"""

    def __init__(self) -> None:
        self._active: GatewayConnection | None = None

    def get_active(self) -> GatewayConnection | None:
        return self._active

    def save(self, connection: GatewayConnection) -> None:
        self._active = connection
