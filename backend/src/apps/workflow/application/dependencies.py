"""工作流应用层 —— FastAPI 依赖注入工厂。

将 handler 实例化逻辑集中于此，方便 api 层通过 ``Depends`` 解耦
对 infrastructure.workflow_service 的直接依赖。
"""

from __future__ import annotations

from backend.src.apps.workflow.application.command_handlers import WorkflowCommandHandler
from backend.src.apps.workflow.application.query_handlers import WorkflowQueryHandler


def get_command_handler() -> WorkflowCommandHandler:
    return WorkflowCommandHandler()


def get_query_handler() -> WorkflowQueryHandler:
    return WorkflowQueryHandler()
