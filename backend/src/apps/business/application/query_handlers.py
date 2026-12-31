"""经营分析上下文 - 查询处理器"""

from typing import TYPE_CHECKING

from ..domain.repositories import (
    BusinessRecordRepository,
    DraftRepository,
)
from .queries import (
    GetBusinessRecordQuery,
    GetDraftQuery,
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
