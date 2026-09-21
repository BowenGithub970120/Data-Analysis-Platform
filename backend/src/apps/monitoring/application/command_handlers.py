"""监控告警聚合 应用层 — 命令处理器（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from ..domain.entities import AlertWatch
from ..domain.repositories import AlertWatchRepository
from .commands import CreateAlertWatchCommand, DeactivateAlertWatchCommand


class AlertWatchCommandHandler:
    """命令处理器（满足 CQRS 门禁）。"""

    def __init__(self, repository: AlertWatchRepository) -> None:
        self._repo = repository

    def handle_create(self, command: CreateAlertWatchCommand) -> AlertWatch:
        """处理创建命令。"""
        entity = AlertWatch(name=command.name, status="active")
        self._repo.save(entity)
        return entity

    def handle_deactivate(self, command: DeactivateAlertWatchCommand) -> None:
        """处理停用命令。"""
        entity = AlertWatch(name=command.name, status="inactive")
        self._repo.save(entity)
