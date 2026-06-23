"""{{ module_name }} 上下文 - 仓储接口"""

from abc import ABC, abstractmethod
from typing import Any

from .entities import {{ class_name }}


class {{ class_name }}Repository(ABC):
    """{{ table_comment }}仓储接口"""

    @abstractmethod
    def get_by_id(self, {{ class_name|lower }}_id: str) -> {{ class_name }} | None:
        """根据ID获取"""
        ...

    @abstractmethod
    def list_items(
        self,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[{{ class_name }}], int]:
        """获取列表"""
        ...

    @abstractmethod
    def create(self, {{ class_name|lower }}: {{ class_name }}) -> str:
        """创建"""
        ...

    @abstractmethod
    def update(self, {{ class_name|lower }}_id: str, data: dict[str, Any]) -> None:
        """更新"""
        ...

    @abstractmethod
    def delete(self, {{ class_name|lower }}_id: str) -> None:
        """删除"""
        ...
