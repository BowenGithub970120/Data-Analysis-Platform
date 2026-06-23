"""
Scheduler Engine 覆盖率测试
==========================
覆盖模块：backend/src/apps/scheduler/infrastructure/scheduler_engine.py
目标覆盖率：80%

测试策略：
- Mock APScheduler
- 测试任务调度、添加、移除、暂停、恢复等功能
"""

from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest


class TestAPSchedulerEngineInit:
    """调度器初始化测试"""

    def test_init_without_log_repo(self):
        """测试无日志仓库初始化"""
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler"):
            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine()

            assert engine._scheduler is not None
            assert engine._log_repo is None
            assert engine._running is False

            engine.shutdown(wait=False)

    def test_init_with_log_repo(self):
        """测试带日志仓库初始化"""
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler"):
            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()

            mock_repo = MagicMock()
            engine = APSchedulerEngine(log_repo=mock_repo)

            assert engine._log_repo is mock_repo

            engine.shutdown(wait=False)


class TestSingletonPattern:
    """单例模式测试"""

    def test_get_instance(self):
        """测试获取单例实例"""
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler"):
            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine1 = APSchedulerEngine.get_instance()
            engine2 = APSchedulerEngine.get_instance()

            assert engine1 is engine2

            engine1.shutdown(wait=False)

    def test_reset_instance(self):
        """测试重置单例"""
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler"):
            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine1 = APSchedulerEngine.get_instance()

            engine1.shutdown(wait=False)
            APSchedulerEngine.reset_instance()

            engine2 = APSchedulerEngine.get_instance()

            assert engine1 is not engine2

            engine2.shutdown(wait=False)


class TestTaskFuncRegistration:
    """任务函数注册测试"""

    def test_register_task_func(self):
        """测试注册任务函数"""
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler"):
            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine()

            def test_func():
                pass

            engine.register_task_func("test_task", test_func)

            assert "test_task" in engine._task_funcs
            assert engine._task_funcs["test_task"] is test_func

            engine.shutdown(wait=False)

    def test_register_multiple_task_funcs(self):
        """测试注册多个任务函数"""
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler"):
            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine()

            def task1():
                pass

            def task2():
                pass

            engine.register_task_func("task1", task1)
            engine.register_task_func("task2", task2)

            assert len(engine._task_funcs) == 2

            engine.shutdown(wait=False)


class TestSchedulerLifecycle:
    """调度器生命周期测试"""

    def test_start_scheduler(self):
        """测试启动调度器"""
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler") as mock_scheduler:
            mock_instance = MagicMock()
            mock_instance.running = False
            mock_scheduler.return_value = mock_instance

            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine()

            engine.start()

            assert engine._running is True
            mock_instance.start.assert_called_once()

            engine.shutdown(wait=False)

    def test_start_already_running(self):
        """测试启动已运行的调度器"""
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler") as mock_scheduler:
            mock_instance = MagicMock()
            mock_instance.running = True
            mock_scheduler.return_value = mock_instance

            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine()

            engine._running = True

            engine.start()

            mock_instance.start.assert_not_called()

            engine.shutdown(wait=False)

    def test_shutdown_scheduler(self):
        """测试关闭调度器"""
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler") as mock_scheduler:
            mock_instance = MagicMock()
            mock_instance.running = True
            mock_scheduler.return_value = mock_instance

            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine()
            engine._running = True

            engine.shutdown(wait=True)

            assert engine._running is False
            mock_instance.shutdown.assert_called_once()

    def test_is_running(self):
        """测试检查运行状态"""
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler") as mock_scheduler:
            mock_instance = MagicMock()
            mock_instance.running = True
            mock_scheduler.return_value = mock_instance

            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine()
            engine._running = True

            assert engine.is_running() is True

            engine.shutdown(wait=False)


class TestAddJob:
    """添加任务测试"""

    @pytest.fixture
    def mock_scheduler_instance(self):
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler") as mock_scheduler:
            mock_instance = MagicMock()
            mock_instance.running = True
            mock_scheduler.return_value = mock_instance

            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine()
            engine._running = True

            yield engine, mock_instance

            engine.shutdown(wait=False)

    def test_add_job_success(self, mock_scheduler_instance):
        """测试添加任务成功"""
        engine, mock_instance = mock_scheduler_instance

        def test_func():
            pass

        engine.register_task_func("test_task", test_func)

        from backend.src.apps.scheduler.domain.entities import ScheduledTask

        task = ScheduledTask(
            id="task_1", name="Test Task", func_name="test_task", cron_expression="*/5 * * * *", enabled=True
        )

        result = engine.add_job(task)

        assert result is True
        mock_instance.add_job.assert_called_once()

    def test_add_job_scheduler_not_running(self, mock_scheduler_instance):
        """测试调度器未运行时添加任务"""
        engine, mock_instance = mock_scheduler_instance
        engine._running = False

        from backend.src.apps.scheduler.domain.entities import ScheduledTask

        task = ScheduledTask(
            id="task_1", name="Test Task", func_name="test_task", cron_expression="*/5 * * * *", enabled=True
        )

        result = engine.add_job(task)

        assert result is False
        mock_instance.add_job.assert_not_called()

    def test_add_job_func_not_registered(self, mock_scheduler_instance):
        """测试任务函数未注册"""
        engine, mock_instance = mock_scheduler_instance

        from backend.src.apps.scheduler.domain.entities import ScheduledTask

        task = ScheduledTask(
            id="task_1", name="Test Task", func_name="unregistered_task", cron_expression="*/5 * * * *", enabled=True
        )

        result = engine.add_job(task)

        assert result is False
        mock_instance.add_job.assert_not_called()

    def test_add_job_with_args(self, mock_scheduler_instance):
        """测试带参数的任务"""
        engine, mock_instance = mock_scheduler_instance

        def test_func(arg1, arg2):
            pass

        engine.register_task_func("test_task", test_func)

        from backend.src.apps.scheduler.domain.entities import ScheduledTask

        task = ScheduledTask(
            id="task_1",
            name="Test Task",
            func_name="test_task",
            cron_expression="*/5 * * * *",
            args='["value1", "value2"]',
            enabled=True,
        )

        result = engine.add_job(task)

        assert result is True

    def test_add_job_with_kwargs(self, mock_scheduler_instance):
        """测试带关键字参数的任务"""
        engine, mock_instance = mock_scheduler_instance

        def test_func(key1="default"):
            pass

        engine.register_task_func("test_task", test_func)

        from backend.src.apps.scheduler.domain.entities import ScheduledTask

        task = ScheduledTask(
            id="task_1",
            name="Test Task",
            func_name="test_task",
            cron_expression="*/5 * * * *",
            kwargs={"key1": "value1"},
            enabled=True,
        )

        result = engine.add_job(task)

        assert result is True


class TestRemoveJob:
    """移除任务测试"""

    @pytest.fixture
    def mock_scheduler_instance(self):
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler") as mock_scheduler:
            mock_instance = MagicMock()
            mock_instance.running = True
            mock_scheduler.return_value = mock_instance

            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine()
            engine._running = True

            yield engine, mock_instance

            engine.shutdown(wait=False)

    def test_remove_job_success(self, mock_scheduler_instance):
        """测试移除任务成功"""
        engine, mock_instance = mock_scheduler_instance

        mock_job = MagicMock()
        mock_instance.get_job.return_value = mock_job

        result = engine.remove_job("task_1")

        assert result is True
        mock_instance.remove_job.assert_called_once_with("task_1")

    def test_remove_job_not_found(self, mock_scheduler_instance):
        """测试移除不存在的任务"""
        engine, mock_instance = mock_scheduler_instance

        mock_instance.get_job.return_value = None

        result = engine.remove_job("nonexistent_task")

        assert result is False
        mock_instance.remove_job.assert_not_called()

    def test_remove_job_exception(self, mock_scheduler_instance):
        """测试移除任务异常"""
        engine, mock_instance = mock_scheduler_instance

        mock_instance.get_job.side_effect = Exception("Remove error")

        result = engine.remove_job("task_1")

        assert result is False


class TestPauseJob:
    """暂停任务测试"""

    @pytest.fixture
    def mock_scheduler_instance(self):
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler") as mock_scheduler:
            mock_instance = MagicMock()
            mock_instance.running = True
            mock_scheduler.return_value = mock_instance

            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine()
            engine._running = True

            yield engine, mock_instance

            engine.shutdown(wait=False)

    def test_pause_job_success(self, mock_scheduler_instance):
        """测试暂停任务成功"""
        engine, mock_instance = mock_scheduler_instance

        mock_job = MagicMock()
        mock_instance.get_job.return_value = mock_job

        result = engine.pause_job("task_1")

        assert result is True
        mock_instance.pause_job.assert_called_once_with("task_1")

    def test_pause_job_not_found(self, mock_scheduler_instance):
        """测试暂停不存在的任务"""
        engine, mock_instance = mock_scheduler_instance

        mock_instance.get_job.return_value = None

        result = engine.pause_job("nonexistent_task")

        assert result is False


class TestResumeJob:
    """恢复任务测试"""

    @pytest.fixture
    def mock_scheduler_instance(self):
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler") as mock_scheduler:
            mock_instance = MagicMock()
            mock_instance.running = True
            mock_scheduler.return_value = mock_instance

            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine()
            engine._running = True

            yield engine, mock_instance

            engine.shutdown(wait=False)

    def test_resume_job_success(self, mock_scheduler_instance):
        """测试恢复任务成功"""
        engine, mock_instance = mock_scheduler_instance

        mock_job = MagicMock()
        mock_instance.get_job.return_value = mock_job

        result = engine.resume_job("task_1")

        assert result is True
        mock_instance.resume_job.assert_called_once_with("task_1")

    def test_resume_job_not_found(self, mock_scheduler_instance):
        """测试恢复不存在的任务"""
        engine, mock_instance = mock_scheduler_instance

        mock_instance.get_job.return_value = None

        result = engine.resume_job("nonexistent_task")

        assert result is False


class TestGetJobs:
    """获取任务列表测试"""

    @pytest.fixture
    def mock_scheduler_instance(self):
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler") as mock_scheduler:
            mock_instance = MagicMock()
            mock_instance.running = True
            mock_scheduler.return_value = mock_instance

            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine()
            engine._running = True

            yield engine, mock_instance

            engine.shutdown(wait=False)

    def test_get_jobs_success(self, mock_scheduler_instance):
        """测试获取任务列表成功"""
        engine, mock_instance = mock_scheduler_instance

        mock_job1 = MagicMock()
        mock_job1.id = "task_1"
        mock_job1.name = "Task 1"
        mock_job1.next_run_time = datetime.now()

        mock_job2 = MagicMock()
        mock_job2.id = "task_2"
        mock_job2.name = "Task 2"
        mock_job2.next_run_time = None

        mock_instance.get_jobs.return_value = [mock_job1, mock_job2]

        result = engine.get_jobs()

        assert isinstance(result, list)
        assert len(result) == 2

    def test_get_jobs_empty(self, mock_scheduler_instance):
        """测试获取空任务列表"""
        engine, mock_instance = mock_scheduler_instance

        mock_instance.get_jobs.return_value = []

        result = engine.get_jobs()

        assert result == []


class TestJobEventListeners:
    """任务事件监听测试"""

    def test_on_job_executed_listener(self):
        """测试任务执行成功监听"""
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler") as mock_scheduler:
            mock_instance = MagicMock()
            mock_scheduler.return_value = mock_instance

            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine(log_repo=MagicMock())

            mock_event = MagicMock()
            mock_event.job_id = "task_1"
            mock_event.scheduled_run_time = datetime.now()

            engine._on_job_executed(mock_event)

            mock_instance.add_listener.assert_called()

            engine.shutdown(wait=False)

    def test_on_job_error_listener(self):
        """测试任务执行错误监听"""
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler") as mock_scheduler:
            mock_instance = MagicMock()
            mock_scheduler.return_value = mock_instance

            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine(log_repo=MagicMock())

            mock_event = MagicMock()
            mock_event.job_id = "task_1"
            mock_event.scheduled_run_time = datetime.now()

            engine._on_job_error(mock_event)

            engine.shutdown(wait=False)

    def test_on_job_missed_listener(self):
        """测试任务错过的监听"""
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler") as mock_scheduler:
            mock_instance = MagicMock()
            mock_scheduler.return_value = mock_instance

            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine(log_repo=MagicMock())

            mock_event = MagicMock()
            mock_event.job_id = "task_1"
            mock_event.scheduled_run_time = datetime.now()

            engine._on_job_missed(mock_event)

            engine.shutdown(wait=False)


class TestCronExpressionParsing:
    """Cron 表达式解析测试"""

    @pytest.fixture
    def mock_scheduler_instance(self):
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler") as mock_scheduler:
            mock_instance = MagicMock()
            mock_instance.running = True
            mock_scheduler.return_value = mock_instance

            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine()
            engine._running = True

            yield engine, mock_instance

            engine.shutdown(wait=False)

    def test_parse_cron_expression_standard(self, mock_scheduler_instance):
        """测试解析标准 cron 表达式"""
        engine, mock_instance = mock_scheduler_instance

        def test_func():
            pass

        engine.register_task_func("test_task", test_func)

        from backend.src.apps.scheduler.domain.entities import ScheduledTask

        task = ScheduledTask(
            id="task_1", name="Test Task", func_name="test_task", cron_expression="0 * * * *", enabled=True
        )

        result = engine.add_job(task)

        assert result is True

    def test_parse_cron_expression_with_args(self, mock_scheduler_instance):
        """测试解析带参数的 cron 表达式"""
        engine, mock_instance = mock_scheduler_instance

        def test_func(msg):
            pass

        engine.register_task_func("test_task", test_func)

        from backend.src.apps.scheduler.domain.entities import ScheduledTask

        task = ScheduledTask(
            id="task_1",
            name="Test Task",
            func_name="test_task",
            cron_expression="*/5 * * * *",
            args='["Hello"]',
            enabled=True,
        )

        result = engine.add_job(task)

        assert result is True


class TestEdgeCases:
    """边界条件测试"""

    def test_add_job_with_empty_func_name(self):
        """测试空函数名添加任务"""
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler") as mock_scheduler:
            mock_instance = MagicMock()
            mock_instance.running = True
            mock_scheduler.return_value = mock_instance

            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine()
            engine._running = True

            from backend.src.apps.scheduler.domain.entities import ScheduledTask

            task = ScheduledTask(
                id="task_1", name="Test Task", func_name="", cron_expression="*/5 * * * *", enabled=True
            )

            result = engine.add_job(task)

            assert result is False

            engine.shutdown(wait=False)

    def test_remove_job_from_stopped_scheduler(self):
        """测试从停止的调度器移除任务"""
        with patch("backend.src.apps.scheduler.infrastructure.scheduler_engine.AsyncIOScheduler") as mock_scheduler:
            mock_instance = MagicMock()
            mock_instance.running = False
            mock_scheduler.return_value = mock_instance

            from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

            APSchedulerEngine.reset_instance()
            engine = APSchedulerEngine()
            engine._running = False

            result = engine.remove_job("task_1")  # noqa: F841

            mock_instance.get_job.assert_called_once_with("task_1")

            engine.shutdown(wait=False)
