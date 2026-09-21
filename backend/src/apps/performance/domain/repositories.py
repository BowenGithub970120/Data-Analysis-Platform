"""绩效分析聚合 领域仓库接口 — 过渡骨架（跑通后可清理）。"""

from __future__ import annotations

import abc

from .entities import PerformanceSnapshot


class PerformanceSnapshotRepository(abc.ABC):
    """占位仓库接口。"""

    @abc.abstractmethod
    def get(self, name: str) -> PerformanceSnapshot | None:
        """按名称获取实体，无则 None。"""
        raise NotImplementedError

    @abc.abstractmethod
    def save(self, entity: PerformanceSnapshot) -> None:
        """保存实体。"""
        raise NotImplementedError
