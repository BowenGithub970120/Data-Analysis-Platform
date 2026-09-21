"""绩效分析聚合 领域层 — 过渡骨架（跑通后可清理）。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class PerformanceSnapshot:
    """绩效分析聚合占位实体（过渡骨架，无业务副作用）。"""

    name: str
    status: str = "active"
    updated_at: datetime | None = field(default=None)

    def __post_init__(self) -> None:
        if self.updated_at is None:
            self.updated_at = datetime.now()

    def is_active(self) -> bool:
        """实体是否处于活跃状态。"""
        return self.status == "active"
