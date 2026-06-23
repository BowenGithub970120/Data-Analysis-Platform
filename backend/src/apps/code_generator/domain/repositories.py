"""代码生成器上下文 - 仓储接口"""

from abc import ABC, abstractmethod
from typing import Any

from .entities import GenConfig, GenHistory


class GenConfigRepository(ABC):
    """生成配置仓储接口"""

    @abstractmethod
    def get_by_id(self, config_id: str) -> GenConfig | None:
        """根据ID获取配置"""
        ...

    @abstractmethod
    def get_by_table_name(self, table_name: str) -> GenConfig | None:
        """根据表名获取配置"""
        ...

    @abstractmethod
    def list_configs(
        self,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[GenConfig], int]:
        """获取配置列表"""
        ...

    @abstractmethod
    def create(self, config: GenConfig) -> str:
        """创建配置"""
        ...

    @abstractmethod
    def update(self, config_id: str, data: dict[str, Any]) -> None:
        """更新配置"""
        ...

    @abstractmethod
    def delete(self, config_id: str) -> None:
        """删除配置"""
        ...

    @abstractmethod
    def exists_by_table_name(self, table_name: str) -> bool:
        """检查表名配置是否存在"""
        ...


class GenHistoryRepository(ABC):
    """生成历史仓储接口"""

    @abstractmethod
    def get_by_id(self, history_id: str) -> GenHistory | None:
        """根据ID获取历史"""
        ...

    @abstractmethod
    def list_histories(
        self,
        table_name: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[GenHistory], int]:
        """获取历史列表"""
        ...

    @abstractmethod
    def create(self, history: GenHistory) -> str:
        """创建历史记录"""
        ...

    @abstractmethod
    def delete_by_table_name(self, table_name: str) -> None:
        """删除表名的所有历史"""
        ...
