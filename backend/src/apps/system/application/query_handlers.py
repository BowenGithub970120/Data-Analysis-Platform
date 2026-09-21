"""系统管理聚合 应用层 — 查询处理器（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from ..domain.entities import SystemSetting
from ..domain.repositories import SystemSettingRepository
from .queries import GetSystemSettingQuery, ListSystemSettingQueries


class SystemQueryHandler:
    """查询处理器。"""

    def __init__(self, repository: SystemSettingRepository) -> None:
        self._repo = repository

    def handle_get(self, query: GetSystemSettingQuery) -> SystemSetting | None:
        """处理按名查询。"""
        return self._repo.get(query.name)

    def handle_list(self, query: ListSystemSettingQueries) -> list[SystemSetting]:
        """处理列表查询（骨架返回空列表）。"""
        return []
