"""经营分析上下文 - 仓储接口"""

from abc import ABC, abstractmethod
from typing import Any

from ..domain.entities import BusinessRecord, Draft


class BusinessRecordRepository(ABC):
    """业务记录仓储接口"""

    @abstractmethod
    def list_records(
        self,
        user_id: str,
        is_admin: bool,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[BusinessRecord], int]:
        """获取业务记录列表"""
        ...

    @abstractmethod
    def get_record(self, record_id: int) -> BusinessRecord | None:
        """获取单个业务记录"""
        ...

    @abstractmethod
    def create_record(self, record: BusinessRecord) -> int:
        """创建业务记录"""
        ...

    @abstractmethod
    def update_record(self, record_id: int, data: dict[str, Any]) -> None:
        """更新业务记录"""
        ...

    @abstractmethod
    def delete_record(self, record_id: int) -> None:
        """删除业务记录"""
        ...


class DraftRepository(ABC):
    """草稿仓储接口"""

    @abstractmethod
    def get_draft(self, user_id: str) -> Draft | None:
        """获取草稿"""
        ...

    @abstractmethod
    def save_draft(self, draft: Draft) -> None:
        """保存草稿"""
        ...

    @abstractmethod
    def delete_draft(self, user_id: str) -> None:
        """删除草稿"""
        ...
