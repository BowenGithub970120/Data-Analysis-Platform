"""系统管理聚合 应用层 — 命令处理器（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from ..domain.entities import SystemSetting
from ..domain.repositories import SystemSettingRepository
from .commands import CreateSystemSettingCommand, DeactivateSystemSettingCommand


class SystemCommandHandler:
    """命令处理器（满足 CQRS 门禁）。"""

    def __init__(self, repository: SystemSettingRepository) -> None:
        self._repo = repository

    def handle_create(self, command: CreateSystemSettingCommand) -> SystemSetting:
        """处理创建命令。"""
        entity = SystemSetting(name=command.name, status="active")
        self._repo.save(entity)
        return entity

    def handle_deactivate(self, command: DeactivateSystemSettingCommand) -> None:
        """处理停用命令。"""
        entity = SystemSetting(name=command.name, status="inactive")
        self._repo.save(entity)
