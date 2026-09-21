"""数据资产聚合 应用层 — 命令处理器（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from ..domain.entities import DataAsset
from ..domain.repositories import DataAssetRepository
from .commands import CreateDataAssetCommand, DeactivateDataAssetCommand


class DataCommandHandler:
    """命令处理器（满足 CQRS 门禁）。"""

    def __init__(self, repository: DataAssetRepository) -> None:
        self._repo = repository

    def handle_create(self, command: CreateDataAssetCommand) -> DataAsset:
        """处理创建命令。"""
        entity = DataAsset(name=command.name, status="active")
        self._repo.save(entity)
        return entity

    def handle_deactivate(self, command: DeactivateDataAssetCommand) -> None:
        """处理停用命令。"""
        entity = DataAsset(name=command.name, status="inactive")
        self._repo.save(entity)
