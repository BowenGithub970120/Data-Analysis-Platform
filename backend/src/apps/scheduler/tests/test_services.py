"""
单元测试: backend/src/apps/scheduler/application/services.py

覆盖 SchedulerService 的 CRUD 和 cron 验证逻辑（使用 InMemory 仓储，无 APScheduler 依赖）。
"""

from unittest.mock import MagicMock

import pytest

from backend.src.apps.scheduler.application.services import SchedulerService
from backend.src.apps.scheduler.domain.entities import (
    ScheduledTask,
    TaskStatus,
)
from backend.src.apps.scheduler.infrastructure.repositories import (
    InMemoryTaskLogRepository,
)


def _make_service(engine_running: bool = False) -> SchedulerService:
    """创建带 InMemory 仓储 + Mock Engine 的 SchedulerService。"""
    task_repo = _InMemoryTaskRepo()
    log_repo = InMemoryTaskLogRepository()
    service = SchedulerService(task_repo, log_repo)

    mock_engine = MagicMock()
    mock_engine.is_running.return_value = engine_running
    service.set_engine(mock_engine)
    return service


class _InMemoryTaskRepo:
    """纯内存的任务仓储，用于测试隔离。"""

    def __init__(self):
        self._store: dict[str, ScheduledTask] = {}

    def save(self, task: ScheduledTask) -> ScheduledTask:
        self._store[task.id] = task
        return task

    def get_by_id(self, task_id: str) -> ScheduledTask | None:
        return self._store.get(task_id)

    def list_all(self) -> list[ScheduledTask]:
        return list(self._store.values())

    def delete(self, task_id: str) -> bool:
        if task_id in self._store:
            del self._store[task_id]
            return True
        return False


# ── SchedulerService 基础 CRUD ──────────────────────────────────────────────


class TestSchedulerServiceCRUD:
    def test_create_task(self):
        svc = _make_service()
        task = svc.create_task(
            name="每小时任务",
            func_name="run_hourly",
            cron_expression="0 * * * *",
        )
        assert task.id is not None
        assert task.name == "每小时任务"
        assert task.status == TaskStatus.PENDING

    def test_create_task_adds_to_scheduler_when_running(self):
        svc = _make_service(engine_running=True)
        svc.create_task("任务", "fn", "0 * * * *")
        svc.engine.add_job.assert_called_once()

    def test_create_task_not_added_when_engine_stopped(self):
        svc = _make_service(engine_running=False)
        svc.create_task("任务", "fn", "0 * * * *")
        svc.engine.add_job.assert_not_called()

    def test_get_task(self):
        svc = _make_service()
        task = svc.create_task("任务", "fn", "0 * * * *")
        found = svc.get_task(task.id)
        assert found is not None
        assert found.id == task.id

    def test_get_task_not_found(self):
        svc = _make_service()
        found = svc.get_task("nonexistent-id")
        assert found is None

    def test_list_tasks_empty(self):
        svc = _make_service()
        tasks = svc.list_tasks()
        assert tasks == []

    def test_list_tasks_multiple(self):
        svc = _make_service()
        svc.create_task("任务1", "fn1", "0 * * * *")
        svc.create_task("任务2", "fn2", "0 0 * * *")
        tasks = svc.list_tasks()
        assert len(tasks) == 2

    def test_update_task_name(self):
        svc = _make_service()
        task = svc.create_task("旧名称", "fn", "0 * * * *")
        updated = svc.update_task(task.id, name="新名称")
        assert updated is not None
        assert updated.name == "新名称"

    def test_update_task_not_found(self):
        svc = _make_service()
        result = svc.update_task("nonexistent", name="x")
        assert result is None

    def test_delete_task(self):
        svc = _make_service()
        task = svc.create_task("任务", "fn", "0 * * * *")
        ok = svc.delete_task(task.id)
        assert ok is True
        assert svc.get_task(task.id) is None

    def test_delete_nonexistent(self):
        svc = _make_service()
        ok = svc.delete_task("nonexistent")
        assert ok is False


# ── 任务状态管理 ──────────────────────────────────────────────────────────


class TestSchedulerServiceStatus:
    def test_start_task(self):
        svc = _make_service()
        task = svc.create_task("任务", "fn", "0 * * * *", enabled=False)
        ok = svc.start_task(task.id)
        assert ok is True
        refreshed = svc.get_task(task.id)
        assert refreshed.enabled is True

    def test_start_task_not_found(self):
        svc = _make_service()
        ok = svc.start_task("nonexistent")
        assert ok is False

    def test_stop_task(self):
        svc = _make_service()
        task = svc.create_task("任务", "fn", "0 * * * *")
        ok = svc.stop_task(task.id)
        assert ok is True
        refreshed = svc.get_task(task.id)
        assert refreshed.enabled is False
        assert refreshed.status == TaskStatus.PAUSED

    def test_run_task_now_no_engine(self):
        svc = _make_service(engine_running=False)
        task = svc.create_task("任务", "fn", "0 * * * *")
        ok = svc.run_task_now(task.id)
        assert ok is True

    def test_run_task_now_not_found(self):
        svc = _make_service()
        ok = svc.run_task_now("nonexistent")
        assert ok is False

    def test_sync_tasks_to_scheduler(self):
        svc = _make_service(engine_running=True)
        svc.create_task("任务1", "fn1", "0 * * * *")
        svc.create_task("任务2", "fn2", "0 0 * * *")
        count = svc.sync_tasks_to_scheduler()
        assert count == 2
        svc.engine.sync_tasks.assert_called_once()


# ── Cron 表达式验证 ──────────────────────────────────────────────────────────


class TestCronValidation:
    def _svc(self) -> SchedulerService:
        return _make_service()

    def test_valid_every_hour(self):
        svc = self._svc()
        # 不应抛出异常
        svc.create_task("t", "f", "0 * * * *")

    def test_valid_every_day_midnight(self):
        svc = self._svc()
        svc.create_task("t", "f", "0 0 * * *")

    def test_valid_every_minute(self):
        svc = self._svc()
        svc.create_task("t", "f", "* * * * *")

    def test_valid_with_step(self):
        svc = self._svc()
        svc.create_task("t", "f", "*/5 * * * *")

    def test_valid_with_range(self):
        svc = self._svc()
        svc.create_task("t", "f", "0 9-17 * * *")

    def test_invalid_too_few_fields(self):
        svc = self._svc()
        with pytest.raises(ValueError, match="5 个字段"):
            svc.create_task("t", "f", "0 * *")

    def test_invalid_minute_out_of_range(self):
        svc = self._svc()
        with pytest.raises(ValueError, match="分钟字段无效"):
            svc.create_task("t", "f", "60 * * * *")

    def test_invalid_hour_out_of_range(self):
        svc = self._svc()
        with pytest.raises(ValueError, match="小时字段无效"):
            svc.create_task("t", "f", "0 25 * * *")
