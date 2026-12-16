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

    # ── 直接门面方法（供 router 通过 Depends 调用） ────────────────

    async def get_workflow(self, user_id: str, workflow_id: str) -> dict[str, Any]:
        """获取工作流详情。"""
        return await self._service.get_workflow(user_id, workflow_id)

    async def list_workflows(self, user_id: str, limit: int, offset: int) -> dict[str, Any]:
        """列出用户的工作流。"""
        return await self._service.list_workflows(user_id, limit, offset)

    async def list_registered_nodes(self) -> dict[str, Any]:
        """列出所有已注册的工作流节点。"""
        return await self._service.list_registered_nodes()

    async def get_node_schema(self, node_name: str) -> dict[str, Any]:
        """获取单个节点的输入输出 schema。"""
        return await self._service.get_node_schema(node_name)

    async def list_templates(self, user_id: str, limit: int, offset: int) -> dict[str, Any]:
        """列出用户的模板工作流。"""
        return await self._service.list_templates(user_id, limit, offset)

    async def get_queue_status(self, user_id: str) -> dict[str, Any]:
        """获取执行队列状态。"""
        return await self._service.get_queue_status(user_id)

    async def list_workflow_logs(
        self,
        user_id: str,
        run_id: str,
        level: str | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> dict[str, Any]:
        """列出工作流运行日志。"""
        return await self._service.list_workflow_logs(user_id, run_id, level, limit, offset)

    async def get_run_status(self, user_id: str, run_id: str) -> dict[str, Any]:
        """获取工作流运行状态。"""
        return await self._service.get_run_status(user_id, run_id)

    async def get_run_status_simple(self, run_id: str) -> dict[str, Any] | None:
        """获取运行状态（轻量版，不验证 user_id）。"""
        return await self._service.get_run_status_simple(run_id)

    async def list_workflow_runs(
        self, user_id: str, workflow_id: str, limit: int = 20, offset: int = 0
    ) -> dict[str, Any]:
        """列出工作流的运行记录。"""
        return await self._service.list_workflow_runs(user_id, workflow_id, limit, offset)
