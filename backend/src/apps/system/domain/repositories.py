"""系统管理聚合 领域仓库接口 — 过渡骨架（跑通后可清理）。"""

from __future__ import annotations

import abc

from .entities import SystemSetting


class SystemSettingRepository(abc.ABC):
    """占位仓库接口。"""

    @abc.abstractmethod
    def get(self, name: str) -> SystemSetting | None:
        """按名称获取实体，无则 None。"""
        raise NotImplementedError

    @abc.abstractmethod
    def save(self, entity: SystemSetting) -> None:
        """保存实体。"""
        raise NotImplementedError
