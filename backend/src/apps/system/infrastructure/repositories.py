"""系统管理聚合 基础设施层 — 仓储实现（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from ..domain.entities import SystemSetting
from ..domain.repositories import SystemSettingRepository


class MemorySystemRepository(SystemSettingRepository):
    """内存仓储（骨架实现）。"""

    def __init__(self) -> None:
        self._store: dict[str, SystemSetting] = {}

    def get(self, name: str) -> SystemSetting | None:
        return self._store.get(name)

    def save(self, entity: SystemSetting) -> None:
        self._store[entity.name] = entity
