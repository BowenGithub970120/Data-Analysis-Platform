"""工作流应用层 —— 查询（CQRS 查询对象）。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GetWorkflowQuery:
    user_id: str
    workflow_id: str


@dataclass(frozen=True)
class ListWorkflowsQuery:
    user_id: str
    limit: int = 100
    offset: int = 0
