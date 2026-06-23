"""
后台任务数据模型
"""

import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

if sys.version_info >= (3, 11):
    from enum import StrEnum

    class _StrEnumBase(StrEnum):
        """Python 3.11+ 使用原生 StrEnum（StrEnum 已继承 str，无需重复继承）"""

        pass
else:

    class _StrEnumBase(str, Enum):  # type: ignore[misc]
        """Python 3.10 兼容 StrEnum"""

        pass


class TaskStatus(_StrEnumBase):
    """任务状态"""

    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


@dataclass
class TaskResult:
    """任务执行结果"""

    task_id: str
    status: TaskStatus
    result: Any = None
    error: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    attempts: int = 0

    @property
    def duration_ms(self) -> float | None:
        """执行耗时（毫秒）。"""
        if self.started_at and self.finished_at:
            delta = self.finished_at - self.started_at
            return delta.total_seconds() * 1000
        return None


@dataclass
class Task:
    """后台任务"""

    id: str
    func: Callable
    args: tuple = field(default_factory=tuple)
    kwargs: dict[str, Any] = field(default_factory=dict)
    status: TaskStatus = TaskStatus.PENDING
    max_retries: int = 0
    timeout: float = 0  # 秒，0 表示无超时
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    result: TaskResult | None = None
