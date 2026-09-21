"""绩效分析聚合 应用层 — 命令处理器（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from ..domain.entities import PerformanceSnapshot
from ..domain.repositories import PerformanceSnapshotRepository
from .commands import CreatePerformanceSnapshotCommand, DeactivatePerformanceSnapshotCommand


class PerformanceCommandHandler:
    """命令处理器（满足 CQRS 门禁）。"""

    def __init__(self, repository: PerformanceSnapshotRepository) -> None:
        self._repo = repository

    def handle_create(self, command: CreatePerformanceSnapshotCommand) -> PerformanceSnapshot:
        """处理创建命令。"""
        entity = PerformanceSnapshot(name=command.name, status="active")
        self._repo.save(entity)
        return entity

    def handle_deactivate(self, command: DeactivatePerformanceSnapshotCommand) -> None:
        """处理停用命令。"""
        entity = PerformanceSnapshot(name=command.name, status="inactive")
        self._repo.save(entity)
