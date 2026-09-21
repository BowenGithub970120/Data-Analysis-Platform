"""监控告警聚合 基础设施层 — 仓储实现（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from ..domain.entities import AlertWatch
from ..domain.repositories import AlertWatchRepository


class MemoryAlertWatchRepository(AlertWatchRepository):
    """内存仓储（骨架实现）。"""

    def __init__(self) -> None:
        self._store: dict[str, AlertWatch] = {}

    def get(self, name: str) -> AlertWatch | None:
        return self._store.get(name)

    def save(self, entity: AlertWatch) -> None:
        self._store[entity.name] = entity
