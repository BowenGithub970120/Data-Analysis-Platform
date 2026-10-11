"""领域仓储接口（抽象基类）。

定义数据访问契约，不依赖具体 ORM 或数据库实现。
基础设施层负责提供具体实现。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class ForecastVersionRepository(ABC):
    """预测版本仓储接口 —— 管理预测版本的持久化。

    领域层定义契约，基础设施层负责具体实现（SQLite / 内存 / 其他）。
    """

    @abstractmethod
    def load_all(self) -> list[dict[str, Any]]:
        """加载所有预测版本，按 created_at 倒序排列。

        Returns:
            预测版本字典列表
        """
        ...

    @abstractmethod
    def save_all(self, rows: list[dict[str, Any]]) -> None:
        """批量保存预测版本（幂等：已存在的 version_id 跳过）。

        Args:
            rows: 预测版本字典列表
        """
        ...

    @abstractmethod
    def upsert(self, version: dict[str, Any]) -> dict[str, Any]:
        """保存或更新单个预测版本（upsert）。

        新插入的版本标记为 adopted=True，旧版本标记为 adopted=False。
        超过保留限制的旧版本会被删除。

        Args:
            version: 预测版本字典

        Returns:
            {"saved_version": dict, "versions": list[dict]}
        """
        ...

    @abstractmethod
    def delete(self, version_id: str) -> dict[str, Any]:
        """删除指定的预测版本。

        Args:
            version_id: 版本 ID

        Returns:
            {"deleted_version_id": str, "versions": list, "draft_version": dict | None}

        Raises:
            ValueError: 未找到要删除的版本
        """
        ...
