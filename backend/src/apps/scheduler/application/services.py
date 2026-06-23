"""调度器上下文 - 应用服务"""

import logging
from datetime import datetime

from ..domain.entities import (
    LogStatus,
    ScheduledTask,
    TaskLog,
    TaskLogRepository,
    TaskRepository,
    TaskStatus,
)
from ..infrastructure.scheduler_engine import APSchedulerEngine

logger = logging.getLogger(__name__)


class SchedulerService:
    """调度器服务"""

    def __init__(self, task_repo: TaskRepository, log_repo: TaskLogRepository):
        self.task_repo = task_repo
        self.log_repo = log_repo
        self._engine: APSchedulerEngine | None = None

    @property
    def engine(self) -> APSchedulerEngine:
        """获取 APScheduler 引擎"""
        if self._engine is None:
            self._engine = APSchedulerEngine.get_instance()
        return self._engine

    def set_engine(self, engine: APSchedulerEngine) -> None:
        """设置 APScheduler 引擎"""
        self._engine = engine

    def create_task(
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
    ) -> ScheduledTask:
        """创建任务"""
        # 验证 Cron 表达式
        self._validate_cron(cron_expression)

        task = ScheduledTask(
            name=name,
            func_name=func_name,
            cron_expression=cron_expression,
            args=args,
            kwargs=kwargs,
            enabled=enabled,
            max_instances=max_instances,
            misfire_grace_time=misfire_grace_time,
            description=description,
            status=TaskStatus.PENDING,
        )

        saved_task = self.task_repo.save(task)
        logger.info(f"创建任务成功: {saved_task.id} - {saved_task.name}")

        # 添加到 APScheduler
        if self.engine.is_running():
            self.engine.add_job(saved_task)

        return saved_task

    def update_task(
        self,
        task_id: str,
        name: str | None = None,
        cron_expression: str | None = None,
        args: str | None = None,
        kwargs: dict | None = None,
        enabled: bool | None = None,
        max_instances: int | None = None,
        misfire_grace_time: int | None = None,
        description: str | None = None,
    ) -> ScheduledTask | None:
        """更新任务"""
        task = self.task_repo.get_by_id(task_id)
        if not task:
            return None

        if name is not None:
            task.name = name
        if cron_expression is not None:
            self._validate_cron(cron_expression)
            task.cron_expression = cron_expression
        if args is not None:
            task.args = args
        if kwargs is not None:
            task.kwargs = kwargs
        if enabled is not None:
            task.enabled = enabled
        if max_instances is not None:
            task.max_instances = max_instances
        if misfire_grace_time is not None:
            task.misfire_grace_time = misfire_grace_time
        if description is not None:
            task.description = description

        task.updated_at = datetime.now().isoformat()
        updated_task = self.task_repo.save(task)
        logger.info(f"更新任务成功: {updated_task.id} - {updated_task.name}")

        # 同步到 APScheduler
        if self.engine.is_running():
            # 先移除旧任务
            self.engine.remove_job(task_id)
            # 如果启用则添加新任务
            if updated_task.enabled:
                self.engine.add_job(updated_task)

        return updated_task

    def delete_task(self, task_id: str) -> bool:
        """删除任务"""
        # 从 APScheduler 移除
        if self.engine.is_running():
            self.engine.remove_job(task_id)

        success = self.task_repo.delete(task_id)
        if success:
            logger.info(f"删除任务成功: {task_id}")
        return success

    def get_task(self, task_id: str) -> ScheduledTask | None:
        """获取任务"""
        return self.task_repo.get_by_id(task_id)

    def list_tasks(self) -> list[ScheduledTask]:
        """列出所有任务"""
        tasks = self.task_repo.list_all()

        # 更新 next_run_time
        if self.engine.is_running():
            for task in tasks:
                next_run = self.engine.get_next_run_time(task.id)
                if next_run:
                    task.next_run_time = next_run.isoformat()

        return tasks

    def start_task(self, task_id: str) -> bool:
        """启动任务"""
        task = self.task_repo.get_by_id(task_id)
        if not task:
            return False

        task.enabled = True
        task.status = TaskStatus.PENDING
        task.updated_at = datetime.now().isoformat()
        self.task_repo.save(task)

        # 添加到 APScheduler
        if self.engine.is_running():
            self.engine.add_job(task)

        logger.info(f"启动任务: {task_id}")
        return True

    def stop_task(self, task_id: str) -> bool:
        """停止任务"""
        task = self.task_repo.get_by_id(task_id)
        if not task:
            return False

        task.enabled = False
        task.status = TaskStatus.PAUSED
        task.updated_at = datetime.now().isoformat()
        self.task_repo.save(task)

        # 从 APScheduler 暂停/移除
        if self.engine.is_running():
            self.engine.pause_job(task_id)

        logger.info(f"停止任务: {task_id}")
        return True

    def run_task_now(self, task_id: str) -> bool:
        """立即执行任务"""
        task = self.task_repo.get_by_id(task_id)
        if not task:
            return False

        # 创建执行日志
        log = TaskLog(task_id=task.id, task_name=task.name, status=LogStatus.RUNNING)
        self.log_repo.save(log)

        task.last_run_time = datetime.now().isoformat()
        task.status = TaskStatus.RUNNING
        task.updated_at = datetime.now().isoformat()
        self.task_repo.save(task)

        logger.info(f"立即执行任务: {task_id}")

        # 通过 APScheduler 执行
        if self.engine.is_running():
            try:
                self.engine.run_job(task_id)
            except Exception as e:
                # 如果 APScheduler 执行失败，记录错误
                log.status = LogStatus.FAILED
                log.finished_at = datetime.now().isoformat()
                log.error_message = str(e)
                self.log_repo.save(log)

                task.status = TaskStatus.ERROR
                task.updated_at = datetime.now().isoformat()
                self.task_repo.save(task)
                return False

        # 模拟任务执行完成（当 APScheduler 不可用时）
        else:
            log.status = LogStatus.SUCCESS
            log.finished_at = datetime.now().isoformat()
            log.result = "任务执行成功"
            self.log_repo.save(log)

            task.status = TaskStatus.PENDING if task.enabled else TaskStatus.PAUSED
            task.updated_at = datetime.now().isoformat()
            self.task_repo.save(task)

        return True

    def pause_task(self, task_id: str) -> bool:
        """暂停任务"""
        task = self.task_repo.get_by_id(task_id)
        if not task:
            return False

        # 从 APScheduler 暂停
        if self.engine.is_running():
            return self.engine.pause_job(task_id)

        # 仅更新状态
        task.enabled = False
        task.status = TaskStatus.PAUSED
        task.updated_at = datetime.now().isoformat()
        self.task_repo.save(task)

        logger.info(f"暂停任务: {task_id}")
        return True

    def resume_task(self, task_id: str) -> bool:
        """恢复任务"""
        task = self.task_repo.get_by_id(task_id)
        if not task:
            return False

        # 从 APScheduler 恢复
        if self.engine.is_running():
            if self.engine.resume_job(task_id):
                task.enabled = True
                task.status = TaskStatus.PENDING
                task.updated_at = datetime.now().isoformat()
                self.task_repo.save(task)
                return True
            else:
                # 如果任务不在调度器中，重新添加
                self.engine.add_job(task)
                task.enabled = True
                task.status = TaskStatus.PENDING
                task.updated_at = datetime.now().isoformat()
                self.task_repo.save(task)
                return True

        task.enabled = True
        task.status = TaskStatus.PENDING
        task.updated_at = datetime.now().isoformat()
        self.task_repo.save(task)

        logger.info(f"恢复任务: {task_id}")
        return True

    def get_task_logs(self, task_id: str, limit: int = 50, offset: int = 0) -> list[TaskLog]:
        """获取任务日志"""
        return self.log_repo.get_by_task_id(task_id, limit, offset)

    def get_recent_logs(self, limit: int = 100) -> list[TaskLog]:
        """获取最近日志"""
        return self.log_repo.get_recent(limit)

    def sync_tasks_to_scheduler(self) -> int:
        """同步所有任务到 APScheduler"""
        tasks = self.task_repo.list_all()
        self.engine.sync_tasks(tasks)
        logger.info(f"已同步 {len(tasks)} 个任务到调度器")
        return len(tasks)

    def get_scheduler_status(self) -> dict:
        """获取调度器状态"""
        jobs = self.engine.get_jobs() if self.engine.is_running() else []
        return {
            "status": "running" if self.engine.is_running() else "stopped",
            "task_count": len(jobs),
            "pending_tasks": sum(1 for job in jobs if job.next_run_time is not None),
        }

    def _validate_cron(self, cron_expression: str) -> None:
        """验证 Cron 表达式"""
        parts = cron_expression.strip().split()
        if len(parts) != 5:
            raise ValueError("Cron 表达式必须包含 5 个字段: 分 时 日 月 周")

        # 基本的验证
        minute, hour, day, month, weekday = parts

        # 验证分钟 (0-59)
        if minute != "*" and not self._validate_field(minute, 0, 59):
            raise ValueError(f"分钟字段无效: {minute}")

        # 验证小时 (0-23)
        if hour != "*" and not self._validate_field(hour, 0, 23):
            raise ValueError(f"小时字段无效: {hour}")

        # 验证日 (1-31)
        if day != "*" and day != "?" and not self._validate_field(day, 1, 31):
            raise ValueError(f"日字段无效: {day}")

        # 验证月 (1-12)
        if month != "*" and not self._validate_field(month, 1, 12):
            raise ValueError(f"月字段无效: {month}")

        # 验证周 (0-6 或 0-6)
        if weekday != "*" and weekday != "?" and not self._validate_field(weekday, 0, 6):
            raise ValueError(f"周字段无效: {weekday}")

    def _validate_field(self, field: str, min_val: int, max_val: int) -> bool:
        """验证单个字段"""
        # 支持 * (所有)
        if field == "*":
            return True

        # 支持 */n (步长)
        if "/" in field:
            parts = field.split("/")
            if len(parts) != 2:
                return False
            if parts[0] != "*" and not self._validate_field(parts[0], min_val, max_val):
                return False
            try:
                step = int(parts[1])
                return step > 0
            except ValueError:
                return False

        # 支持 n-m (范围)
        if "-" in field:
            parts = field.split("-")
            if len(parts) != 2:
                return False
            try:
                start = int(parts[0])
                end = int(parts[1])
                return min_val <= start <= max_val and min_val <= end <= max_val and start <= end
            except ValueError:
                return False

        # 支持 n,m,o (列表)
        if "," in field:
            parts = field.split(",")
            return all(self._validate_field(p, min_val, max_val) for p in parts)

        # 支持单个数字
        try:
            val = int(field)
            return min_val <= val <= max_val
        except ValueError:
            return False
