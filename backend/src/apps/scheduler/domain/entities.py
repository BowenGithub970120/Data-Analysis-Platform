"""调度器上下文 - 领域层"""

import uuid
from datetime import datetime
from enum import Enum


class TaskStatus(str, Enum):
    """任务状态"""

    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    ERROR = "error"


class LogStatus(str, Enum):
    """日志状态"""

    SUCCESS = "success"
    FAILED = "failed"
    RUNNING = "running"


class ScheduledTask:
    """定时任务实体"""

    def __init__(
        self,
        name: str,
        func_name: str,
        cron_expression: str,
        args: str | None = None,
        kwargs: dict | None = None,
        enabled: bool = True,
        max_instances: int = 1,
        misfire_grace_time: int | None = None,
        description: str | None = None,
        id: str | None = None,
        next_run_time: str | None = None,
        last_run_time: str | None = None,
        status: TaskStatus = TaskStatus.PENDING,
        created_at: str | None = None,
        updated_at: str | None = None,
    ):
        self.id = id or str(uuid.uuid4())
        self.name = name
        self.func_name = func_name
        self.cron_expression = cron_expression
        self.args = args
        self.kwargs = kwargs or {}
        self.enabled = enabled
        self.max_instances = max_instances
        self.misfire_grace_time = misfire_grace_time
        self.description = description
        self.next_run_time = next_run_time
        self.last_run_time = last_run_time
        self.status = status
        self.created_at = created_at or datetime.now().isoformat()
        self.updated_at = updated_at or datetime.now().isoformat()

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "func_name": self.func_name,
            "cron_expression": self.cron_expression,
            "args": self.args,
            "kwargs": self.kwargs,
            "enabled": self.enabled,
            "max_instances": self.max_instances,
            "misfire_grace_time": self.misfire_grace_time,
            "next_run_time": self.next_run_time,
            "last_run_time": self.last_run_time,
            "status": self.status.value if isinstance(self.status, TaskStatus) else self.status,
            "description": self.description,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ScheduledTask":
        """从字典创建"""
        status = data.get("status", TaskStatus.PENDING)
        if isinstance(status, str):
            status = TaskStatus(status)
        return cls(
            id=data.get("id"),
            name=data["name"],
            func_name=data["func_name"],
            cron_expression=data["cron_expression"],
            args=data.get("args"),
            kwargs=data.get("kwargs"),
            enabled=data.get("enabled", True),
            max_instances=data.get("max_instances", 1),
            misfire_grace_time=data.get("misfire_grace_time"),
            description=data.get("description"),
            next_run_time=data.get("next_run_time"),
            last_run_time=data.get("last_run_time"),
            status=status,
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
        )


class TaskLog:
    """任务日志实体"""

    def __init__(
        self,
        task_id: str,
        task_name: str,
        status: LogStatus,
        started_at: str | None = None,
        finished_at: str | None = None,
        duration_ms: int | None = None,
        error_message: str | None = None,
        result: str | None = None,
        id: str | None = None,
    ):
        self.id = id or str(uuid.uuid4())
        self.task_id = task_id
        self.task_name = task_name
        self.status = status
        self.started_at = started_at or datetime.now().isoformat()
        self.finished_at = finished_at
        self.duration_ms = duration_ms
        self.error_message = error_message
        self.result = result

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "task_id": self.task_id,
            "task_name": self.task_name,
            "status": self.status.value if isinstance(self.status, LogStatus) else self.status,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "duration_ms": self.duration_ms,
            "error_message": self.error_message,
            "result": self.result,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TaskLog":
        """从字典创建"""
        status = data.get("status", LogStatus.RUNNING)
        if isinstance(status, str):
            status = LogStatus(status)
        return cls(
            id=data.get("id"),
            task_id=data["task_id"],
            task_name=data["task_name"],
            status=status,
            started_at=data.get("started_at"),
            finished_at=data.get("finished_at"),
            duration_ms=data.get("duration_ms"),
            error_message=data.get("error_message"),
            result=data.get("result"),
        )


class TaskRepository:
    """任务仓储接口"""

    def save(self, task: ScheduledTask) -> ScheduledTask:
        """保存任务"""
        raise NotImplementedError

    def get_by_id(self, task_id: str) -> ScheduledTask | None:
        """根据 ID 获取任务"""
        raise NotImplementedError

    def list_all(self) -> list[ScheduledTask]:
        """列出所有任务"""
        raise NotImplementedError

    def delete(self, task_id: str) -> bool:
        """删除任务"""
        raise NotImplementedError


class TaskLogRepository:
    """任务日志仓储接口"""

    def save(self, log: TaskLog) -> TaskLog:
        """保存日志"""
        raise NotImplementedError

    def get_by_task_id(self, task_id: str, limit: int = 50, offset: int = 0) -> list[TaskLog]:
        """根据任务 ID 获取日志"""
        raise NotImplementedError

    def get_recent(self, limit: int = 100) -> list[TaskLog]:
        """获取最近的日志"""
        raise NotImplementedError
