"""工作流应用层 —— 命令处理器（编排委托 infrastructure.workflow_service）。

命令处理器保持与控制层（api）解耦；IO 副作用全部下沉到 WorkflowService。
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from backend.src.apps.workflow.application.commands import (
    CancelRunCommand,
    CreateWorkflowCommand,
    RunWorkflowCommand,
)
from backend.src.apps.workflow.infrastructure.workflow_service import WorkflowService

logger = logging.getLogger(__name__)


class WorkflowCommandHandler:
    """工作流写命令处理器。"""

    def __init__(self, service: WorkflowService | None = None) -> None:
        self._service = service or WorkflowService()

    async def handle(self, command: Any) -> dict[str, Any]:
        """分发命令到具体处理方法。"""
        if isinstance(command, CreateWorkflowCommand):
            return await self.create_workflow(command)
        if isinstance(command, RunWorkflowCommand):
            return await self.run_workflow(command)
        if isinstance(command, CancelRunCommand):
            return await self.cancel_run(command)
        raise TypeError(f"不支持的命令类型: {type(command).__name__}")

    # ── CQRS 命令对象入口（保留原有骨架） ────────────────────────

    async def create_workflow(self, command: CreateWorkflowCommand) -> dict[str, Any]:
        return await self._service.create_workflow(
            command.user_id,
            {"name": command.name, "nodes": command.nodes, "edges": command.edges, "description": command.description},
        )

    async def run_workflow(self, command: RunWorkflowCommand) -> dict[str, Any]:
        return await self._service.run_workflow(command.user_id, command.workflow_id, parameters=command.inputs)

    async def cancel_run(self, command: CancelRunCommand) -> dict[str, Any]:
        return await self._service.cancel_workflow_run(command.user_id, command.run_id)

    # ── 直接门面方法（供 router 通过 Depends 调用） ────────────────

    async def create_workflow_raw(self, user_id: str, payload: dict) -> dict[str, Any]:
        """创建工作流（直接接收 user_id + payload，router 门面）。"""
        return await self._service.create_workflow(user_id, payload)

    async def update_workflow(self, user_id: str, workflow_id: str, payload: dict) -> dict[str, Any]:
        """更新工作流。"""
        return await self._service.update_workflow(user_id, workflow_id, payload)

    async def delete_workflow(self, user_id: str, workflow_id: str) -> dict[str, Any]:
        """删除工作流。"""
        return await self._service.delete_workflow(user_id, workflow_id)

    async def run_workflow_raw(
        self,
        user_id: str,
        workflow_id: str,
        run_id: str | None = None,
        on_progress: Callable[[dict], None] | None = None,
    ) -> dict[str, Any]:
        """运行工作流（带 run_id / on_progress，router 门面）。"""
        return await self._service.run_workflow(user_id, workflow_id, run_id=run_id, on_progress=on_progress)

    async def cancel_workflow_run(self, user_id: str, run_id: str) -> dict[str, Any]:
        """取消工作流运行。"""
        return await self._service.cancel_workflow_run(user_id, run_id)

    async def validate_workflow(self, user_id: str, workflow_id: str) -> dict[str, Any]:
        """校验工作流配置。"""
        return await self._service.validate_workflow(user_id, workflow_id)

    async def copy_workflow(self, user_id: str, workflow_id: str, new_name: str | None = None) -> dict[str, Any]:
        """复制工作流。"""
        return await self._service.copy_workflow(user_id, workflow_id, new_name)

    async def save_as_template(
        self,
        user_id: str,
        workflow_id: str,
        template_name: str,
        description: str | None,
    ) -> dict[str, Any]:
        """将工作流保存为模板。"""
        return await self._service.save_as_template(user_id, workflow_id, template_name, description)
