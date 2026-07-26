"""
单元测试: backend/src/apps/scheduler/domain/entities.py

覆盖 ScheduledTask、TaskLog 实体和 TaskStatus、LogStatus 枚举的核心行为。
"""

from backend.src.apps.scheduler.domain.entities import (
    LogStatus,
    ScheduledTask,
    TaskLog,
    TaskStatus,
)


class TestScheduledTask:
    def _make(self, **kwargs) -> ScheduledTask:
        defaults = {
            "name": "测试任务",
            "func_name": "run_test",
            "cron_expression": "0 * * * *",
        }
        defaults.update(kwargs)
        return ScheduledTask(**defaults)

    def test_create_basic(self):
        task = self._make()
        assert task.name == "测试任务"
        assert task.func_name == "run_test"
        assert task.cron_expression == "0 * * * *"
        assert task.enabled is True
        assert task.status == TaskStatus.PENDING
        assert task.id is not None
        assert task.created_at is not None

    def test_auto_generates_id(self):
        t1 = self._make()
        t2 = self._make()
        assert t1.id != t2.id

    def test_custom_id(self):
        task = self._make(id="custom-id-123")
        assert task.id == "custom-id-123"

    def test_to_dict(self):
        task = self._make()
        d = task.to_dict()
        assert d["name"] == "测试任务"
        assert d["func_name"] == "run_test"
        assert d["enabled"] is True
        assert d["status"] == TaskStatus.PENDING.value

    def test_from_dict_roundtrip(self):
        task = self._make()
        d = task.to_dict()
        restored = ScheduledTask.from_dict(d)
        assert restored.id == task.id
        assert restored.name == task.name
        assert restored.cron_expression == task.cron_expression
        assert restored.status == task.status

    def test_from_dict_status_string(self):
        task = ScheduledTask.from_dict(
            {
                "name": "任务",
                "func_name": "fn",
                "cron_expression": "* * * * *",
                "status": "running",
            }
        )
        assert task.status == TaskStatus.RUNNING

    def test_kwargs_default_to_empty_dict(self):
        task = self._make()
        assert task.kwargs == {}

    def test_max_instances_default(self):
        task = self._make()
        assert task.max_instances == 1


class TestTaskLog:
    def _make(self, **kwargs) -> TaskLog:
        defaults = {
            "task_id": "task-001",
            "task_name": "测试任务",
            "status": LogStatus.SUCCESS,
        }
        defaults.update(kwargs)
        return TaskLog(**defaults)

    def test_create_basic(self):
        log = self._make()
        assert log.task_id == "task-001"
        assert log.status == LogStatus.SUCCESS
        assert log.id is not None
        assert log.started_at is not None

    def test_auto_generates_id(self):
        l1 = self._make()
        l2 = self._make()
        assert l1.id != l2.id

    def test_to_dict(self):
        log = self._make()
        d = log.to_dict()
        assert d["task_id"] == "task-001"
        assert d["status"] == LogStatus.SUCCESS.value
        assert "started_at" in d

    def test_from_dict_roundtrip(self):
        log = self._make(duration_ms=150, result="ok")
        d = log.to_dict()
        restored = TaskLog.from_dict(d)
        assert restored.id == log.id
        assert restored.task_id == log.task_id
        assert restored.status == log.status
        assert restored.duration_ms == 150

    def test_from_dict_status_string(self):
        log = TaskLog.from_dict(
            {
                "task_id": "t1",
                "task_name": "name",
                "status": "failed",
            }
        )
        assert log.status == LogStatus.FAILED

    def test_error_message_optional(self):
        log = self._make(status=LogStatus.FAILED, error_message="连接超时")
        assert log.error_message == "连接超时"
        d = log.to_dict()
        assert d["error_message"] == "连接超时"


class TestTaskStatus:
    def test_values(self):
        assert TaskStatus.PENDING == "pending"
        assert TaskStatus.RUNNING == "running"
        assert TaskStatus.PAUSED == "paused"
        assert TaskStatus.ERROR == "error"


class TestLogStatus:
    def test_values(self):
        assert LogStatus.SUCCESS == "success"
        assert LogStatus.FAILED == "failed"
        assert LogStatus.RUNNING == "running"
