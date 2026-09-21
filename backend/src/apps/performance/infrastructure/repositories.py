"""绩效分析聚合 基础设施层 — 仓储实现（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from ..domain.entities import PerformanceSnapshot
from ..domain.repositories import PerformanceSnapshotRepository


class MemoryPerformanceRepository(PerformanceSnapshotRepository):
    """内存仓储（骨架实现）。"""

    def __init__(self) -> None:
        self._store: dict[str, PerformanceSnapshot] = {}

    def get(self, name: str) -> PerformanceSnapshot | None:
        return self._store.get(name)

    def save(self, entity: PerformanceSnapshot) -> None:
        self._store[entity.name] = entity
