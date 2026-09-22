"""工作流应用层 —— 查询处理器（委托 infrastructure.workflow_service）。"""

from __future__ import annotations

from typing import Any

from backend.src.apps.workflow.application.queries import GetWorkflowQuery, ListWorkflowsQuery
from backend.src.apps.workflow.infrastructure.workflow_service import WorkflowService


class WorkflowQueryHandler:
    """工作流读查询处理器。"""

    def __init__(self, service: WorkflowService | None = None) -> None:
        self._service = service or WorkflowService()

    async def handle(self, query: Any) -> dict[str, Any]:
        if isinstance(query, GetWorkflowQuery):
            return await self._service.get_workflow(query.user_id, query.workflow_id)
        if isinstance(query, ListWorkflowsQuery):
            return await self._service.list_workflows(query.user_id, query.limit, query.offset)
        raise TypeError(f"不支持的查询类型: {type(query).__name__}")
