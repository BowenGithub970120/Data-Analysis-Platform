"""经营分析上下文 - 仓储接口"""

from abc import ABC, abstractmethod
from typing import Any

from ..domain.entities import BreakEvenScenario, BusinessRecord, Draft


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


class BreakEvenScenarioRepository(ABC):
    """盈亏平衡方案仓储接口"""

    @abstractmethod
    def list_scenarios(self, user_id: str) -> list[BreakEvenScenario]:
        """获取方案列表"""
        ...

    @abstractmethod
    def get_scenario(self, user_id: str, scenario_id: str) -> BreakEvenScenario | None:
        """获取单个方案"""
        ...

    @abstractmethod
    def create_scenario(self, scenario: BreakEvenScenario) -> str:
        """创建方案"""
        ...

    @abstractmethod
    def update_scenario(self, user_id: str, scenario_id: str, data: dict[str, Any]) -> None:
        """更新方案"""
        ...

    @abstractmethod
    def delete_scenario(self, user_id: str, scenario_id: str) -> None:
        """删除方案"""
        ...
