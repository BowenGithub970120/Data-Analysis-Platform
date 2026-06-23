"""经营分析上下文 - CQRS 命令"""

from dataclasses import dataclass
from typing import Any


@dataclass
class CreateBusinessRecordCommand:
    """创建业务记录命令"""

    user_id: str
    user_email: str
    user_name: str
    business_data: dict[str, Any]


@dataclass
class UpdateBusinessRecordCommand:
    """更新业务记录命令"""

    record_id: int
    record_user_id: str
    request_user_id: str
    is_admin: bool
    business_data: dict[str, Any]


@dataclass
class DeleteBusinessRecordCommand:
    """删除业务记录命令"""

    record_id: int
    record_user_id: str
    request_user_id: str
    is_admin: bool


@dataclass
class SaveDraftCommand:
    """保存草稿命令"""

    user_id: str
    email: str
    draft_data: dict[str, Any]
    current_step: int


@dataclass
class DeleteDraftCommand:
    """删除草稿命令"""

    user_id: str


@dataclass
class CreateBreakEvenScenarioCommand:
    """创建盈亏平衡方案命令"""

    user_id: str
    name: str
    params: dict[str, Any]


@dataclass
class UpdateBreakEvenScenarioCommand:
    """更新盈亏平衡方案命令"""

    user_id: str
    scenario_id: str
    name: str | None = None
    params: dict[str, Any] | None = None
    results: dict[str, Any] | None = None


@dataclass
class DeleteBreakEvenScenarioCommand:
    """删除盈亏平衡方案命令"""

    user_id: str
    scenario_id: str
