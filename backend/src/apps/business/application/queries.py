"""经营分析上下文 - CQRS 查询"""

from dataclasses import dataclass


@dataclass
class ListBusinessRecordsQuery:
    """查询业务记录列表"""

    user_id: str
    is_admin: bool
    keyword: str | None = None
    page: int = 1
    page_size: int = 20


@dataclass
class GetBusinessRecordQuery:
    """获取单个业务记录"""

    record_id: int


@dataclass
class GetDraftQuery:
    """获取草稿"""

    user_id: str


@dataclass
class ListBreakEvenScenariosQuery:
    """查询盈亏平衡方案列表"""

    user_id: str


@dataclass
class GetBreakEvenScenarioQuery:
    """获取单个盈亏平衡方案"""

    user_id: str
    scenario_id: str
