"""经营分析上下文 - 查询处理器"""

from typing import TYPE_CHECKING

from ..domain.repositories import (
    BreakEvenScenarioRepository,
    BusinessRecordRepository,
    DraftRepository,
)
from .queries import (
    GetBreakEvenScenarioQuery,
    GetBusinessRecordQuery,
    GetDraftQuery,
    ListBreakEvenScenariosQuery,
    ListBusinessRecordsQuery,
)

if TYPE_CHECKING:
    pass


class BusinessQueryHandler:
    """业务记录查询处理器"""

    def __init__(self, record_repo: BusinessRecordRepository):
        self._record_repo = record_repo

    def handle_list(self, query: ListBusinessRecordsQuery) -> dict:
        """处理查询业务记录列表"""
        records, total = self._record_repo.list_records(
            user_id=query.user_id,
            is_admin=query.is_admin,
            keyword=query.keyword,
            page=query.page,
            page_size=query.page_size,
        )
        return {
            "records": [r.to_dict() for r in records],
            "total": total,
            "success": True,
            "data": [r.to_dict() for r in records],
        }

    def handle_get(self, query: GetBusinessRecordQuery) -> dict:
        """处理获取单个业务记录"""
        record = self._record_repo.get_record(query.record_id)
        if not record:
            return {"success": False, "error": "业务记录不存在", "code": 404}
        return {"data": record.to_dict(), "success": True}


class DraftQueryHandler:
    """草稿查询处理器"""

    def __init__(self, draft_repo: DraftRepository):
        self._draft_repo = draft_repo

    def handle_get(self, query: GetDraftQuery) -> dict:
        """处理获取草稿"""
        draft = self._draft_repo.get_draft(query.user_id)
        return {"data": draft.to_dict() if draft else None}


class BreakEvenQueryHandler:
    """盈亏平衡查询处理器"""

    def __init__(self, scenario_repo: BreakEvenScenarioRepository):
        self._scenario_repo = scenario_repo

    def handle_list_scenarios(self, query: ListBreakEvenScenariosQuery) -> dict:
        """处理查询方案列表"""
        scenarios = self._scenario_repo.list_scenarios(query.user_id)
        return {
            "data": [s.to_dict() for s in scenarios],
            "success": True,
        }

    def handle_get_scenario(self, query: GetBreakEvenScenarioQuery) -> dict:
        """处理获取单个方案"""
        scenario = self._scenario_repo.get_scenario(query.user_id, query.scenario_id)
        if not scenario:
            return {"success": False, "error": "方案不存在", "code": 404}
        return {"data": scenario.to_dict(), "success": True}
