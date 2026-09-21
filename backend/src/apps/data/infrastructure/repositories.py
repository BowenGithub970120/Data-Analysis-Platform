"""数据资产聚合 基础设施层 — 仓储实现（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from ..domain.entities import DataAsset
from ..domain.repositories import DataAssetRepository


class MemoryDataRepository(DataAssetRepository):
    """内存仓储（骨架实现）。"""

    def __init__(self) -> None:
        self._store: dict[str, DataAsset] = {}

    def get(self, name: str) -> DataAsset | None:
        return self._store.get(name)

    def save(self, entity: DataAsset) -> None:
        self._store[entity.name] = entity
