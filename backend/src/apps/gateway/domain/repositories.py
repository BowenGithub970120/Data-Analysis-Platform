"""Gateway 领域仓库接口 — 过渡骨架（跑通后可清理）。"""

from __future__ import annotations

import abc

from .entities import GatewayConnection


class GatewayRepository(abc.ABC):
    """网关连接仓库接口。"""

    @abc.abstractmethod
    def get_active(self) -> GatewayConnection | None:
        """返回当前活跃连接，无则 None。"""
        raise NotImplementedError

    @abc.abstractmethod
    def save(self, connection: GatewayConnection) -> None:
        """保存连接快照。"""
        raise NotImplementedError
