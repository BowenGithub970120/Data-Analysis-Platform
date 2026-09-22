"""工作流应用层 —— 命令处理器（编排委托 infrastructure.workflow_service）。

命令处理器保持与控制层（api）解耦；IO 副作用全部下沉到 WorkflowService。
"""

from __future__ import annotations

import logging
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

    async def create_workflow(self, command: CreateWorkflowCommand) -> dict[str, Any]:
        return await self._service.create_workflow(
            command.user_id,
            {"name": command.name, "nodes": command.nodes, "edges": command.edges, "description": command.description},
        )

    async def run_workflow(self, command: RunWorkflowCommand) -> dict[str, Any]:
        return await self._service.run_workflow(command.user_id, command.workflow_id, parameters=command.inputs)

    async def cancel_run(self, command: CancelRunCommand) -> dict[str, Any]:
        return await self._service.cancel_workflow_run(command.user_id, command.run_id)
