"""绩效分析聚合 应用层 — 查询处理器（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from ..domain.entities import PerformanceSnapshot
from ..domain.repositories import PerformanceSnapshotRepository
from .queries import GetPerformanceSnapshotQuery, ListPerformanceSnapshotQueries


class PerformanceQueryHandler:
    """查询处理器。"""

    def __init__(self, repository: PerformanceSnapshotRepository) -> None:
        self._repo = repository

    def handle_get(self, query: GetPerformanceSnapshotQuery) -> PerformanceSnapshot | None:
        """处理按名查询。"""
        return self._repo.get(query.name)

    def handle_list(self, query: ListPerformanceSnapshotQueries) -> list[PerformanceSnapshot]:
        """处理列表查询（骨架返回空列表）。"""
        return []
