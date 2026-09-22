"""工作流应用层 —— 命令（CQRS 命令对象）。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class CreateWorkflowCommand:
    user_id: str
    name: str
    nodes: list[dict[str, Any]] = field(default_factory=list)
    edges: list[dict[str, str]] = field(default_factory=list)
    description: str = ""


@dataclass(frozen=True)
class RunWorkflowCommand:
    user_id: str
    workflow_id: str
    inputs: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CancelRunCommand:
    user_id: str
    run_id: str
