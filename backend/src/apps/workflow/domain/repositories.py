"""工作流领域 —— 仓储端口（Port）与领域服务接口。

具体实现位于 infrastructure/workflow_service.py（WorkflowService）。
此处定义 application 层可编程调用的端口，使编排层不直接耦合基础设施实现。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from backend.src.apps.workflow.domain.entities import Workflow, WorkflowRun


class WorkflowRepository(ABC):
    """工作流聚合仓储端口。"""

    @abstractmethod
    async def get(self, user_id: str, workflow_id: str) -> Workflow:
        raise NotImplementedError

    @abstractmethod
    async def list(self, user_id: str, limit: int, offset: int) -> list[Workflow]:
        raise NotImplementedError


class WorkflowExecutor(ABC):
    """工作流执行器端口（委托 running 引擎）。"""

    @abstractmethod
    async def run(self, user_id: str, workflow_id: str, inputs: dict[str, Any]) -> WorkflowRun:
        raise NotImplementedError
