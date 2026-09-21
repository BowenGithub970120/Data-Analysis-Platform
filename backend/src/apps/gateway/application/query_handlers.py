"""Gateway 应用层 — 查询处理器（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from ..domain.entities import GatewayConnection
from ..domain.repositories import GatewayRepository
from .queries import GetGatewayQuery, ListGatewayQueries


class GatewayQueryHandler:
    """网关查询处理器。"""

    def __init__(self, repository: GatewayRepository) -> None:
        self._repo = repository

    def handle_get(self, query: GetGatewayQuery) -> GatewayConnection | None:
        """处理当前连接查询。"""
        return self._repo.get_active()

    def handle_list(self, query: ListGatewayQueries) -> list[GatewayConnection]:
        """处理历史连接查询（骨架返回当前一条）。"""
        current = self._repo.get_active()
        return [current] if current else []
