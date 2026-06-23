"""调度器上下文

提供定时任务调度功能，基于 APScheduler。

Example:
    >>> from backend.src.apps.scheduler import SchedulerService
    >>> from backend.src.apps.scheduler.infrastructure import SQLiteTaskRepository
    >>> task_repo = SQLiteTaskRepository()
    >>> service = SchedulerService(task_repo, ...)
"""

# 声明架构模式：本模块使用 service-only 模式（无 CQRS）
# architecture_check.py 会读取此变量并跳过 CQRS 相关检查
__architecture_pattern__ = "service-only"

from .api import router
from .application import SchedulerService
from .domain import (
    LogStatus,
    ScheduledTask,
    TaskLog,
    TaskLogRepository,
    TaskRepository,
    TaskStatus,
)
from .infrastructure import InMemoryTaskLogRepository, SQLiteTaskRepository

__all__ = [
    # Domain
    "ScheduledTask",
    "TaskLog",
    "TaskRepository",
    "TaskLogRepository",
    "TaskStatus",
    "LogStatus",
    # Application
    "SchedulerService",
    # Infrastructure
    "SQLiteTaskRepository",
    "InMemoryTaskLogRepository",
    # API
    "router",
]
