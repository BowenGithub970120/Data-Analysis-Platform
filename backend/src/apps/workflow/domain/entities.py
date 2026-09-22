"""工作流领域 —— 领域模型。

工作流的持久化、节点执行引擎位于 infrastructure 层；本层定义纯领域概念：
工作流聚合（Workflow）、节点、执行状态与仓储端口，供 application 编排与 api 复用。
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import Any


class WorkflowStatus(str, enum.Enum):
    """工作流生命周期状态。"""

    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class RunStatus(str, enum.Enum):
    """工作流运行状态。"""

    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELED = "canceled"


@dataclass(frozen=True)
class WorkflowNode:
    """工作流中的节点定义（纯数据）。"""

    id: str
    name: str
    node_type: str
    config: dict[str, Any] = field(default_factory=dict)
    position: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class Workflow:
    """工作流聚合根（只读视图，写操作由仓储/服务承担）。"""

    id: str
    user_id: str
    name: str
    status: WorkflowStatus = WorkflowStatus.DRAFT
    nodes: list[WorkflowNode] = field(default_factory=list)
    edges: list[dict[str, str]] = field(default_factory=list)
    description: str = ""
    created_at: str = ""
    updated_at: str = ""


@dataclass(frozen=True)
class WorkflowRun:
    """一次工作流运行的领域视图。"""

    run_id: str
    workflow_id: str
    status: RunStatus = RunStatus.PENDING
    created_at: str = ""
    result: dict[str, Any] = field(default_factory=dict)
