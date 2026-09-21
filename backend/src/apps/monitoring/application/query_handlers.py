"""监控告警聚合 应用层 — 查询处理器（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from ..domain.entities import AlertWatch
from ..domain.repositories import AlertWatchRepository
from .queries import GetAlertWatchQuery, ListAlertWatchQueries


class AlertWatchQueryHandler:
    """查询处理器。"""

    def __init__(self, repository: AlertWatchRepository) -> None:
        self._repo = repository

    def handle_get(self, query: GetAlertWatchQuery) -> AlertWatch | None:
        """处理按名查询。"""
        return self._repo.get(query.name)

    def handle_list(self, query: ListAlertWatchQueries) -> list[AlertWatch]:
        """处理列表查询（骨架返回空列表）。"""
        return []
