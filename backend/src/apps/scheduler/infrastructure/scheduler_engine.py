"""调度器上下文 - APScheduler 引擎（已实现）"""

import gzip
import json
import logging
import shutil
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED, EVENT_JOB_MISSED
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from ..domain.entities import LogStatus, ScheduledTask, TaskLog, TaskLogRepository

logger = logging.getLogger(__name__)


class APSchedulerEngine:
    """
    APScheduler 调度引擎

    封装 APScheduler 的 AsyncIOScheduler，提供任务管理功能。
    """

    _instance: "APSchedulerEngine | None" = None

    def __init__(
        self,
        log_repo: TaskLogRepository | None = None,
    ):
        self._scheduler = AsyncIOScheduler(
            timezone="Asia/Shanghai",
            job_defaults={
                "coalesce": True,  # 合并错过的执行
                "max_instances": 1,
                "misfire_grace_time": 300,  # 5分钟容忍
            },
        )
        self._log_repo = log_repo
        self._task_funcs: dict[str, Callable] = {}  # 注册的任务函数
        self._running = False

        # 监听事件
        self._scheduler.add_listener(self._on_job_executed, EVENT_JOB_EXECUTED)
        self._scheduler.add_listener(self._on_job_error, EVENT_JOB_ERROR)
        self._scheduler.add_listener(self._on_job_missed, EVENT_JOB_MISSED)

    @classmethod
    def get_instance(cls) -> "APSchedulerEngine":
        """获取单例实例"""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset_instance(cls) -> None:
        """重置单例（用于测试）"""
        if cls._instance is not None:
            cls._instance.shutdown(wait=False)
            cls._instance = None

    def register_task_func(self, func_name: str, func: Callable) -> None:
        """注册任务函数"""
        self._task_funcs[func_name] = func
        logger.info(f"注册任务函数: {func_name}")

    def start(self) -> None:
        """启动调度器"""
        if not self._scheduler.running:
            self._scheduler.start()
            self._running = True
            logger.info("APScheduler 调度器已启动")

    def shutdown(self, wait: bool = True) -> None:
        """关闭调度器"""
        if self._scheduler.running:
            self._scheduler.shutdown(wait=wait)
            self._running = False
            logger.info("APScheduler 调度器已关闭")

    def is_running(self) -> bool:
        """检查调度器是否运行"""
        return self._scheduler.running

    def add_job(self, task: ScheduledTask) -> bool:
        """
        添加任务到调度器

        Args:
            task: 任务实体

        Returns:
            是否添加成功
        """
        if not self._running:
            logger.warning("调度器未启动，无法添加任务")
            return False

        try:
            func = self._task_funcs.get(task.func_name)
            if func is None:
                logger.error(f"任务函数未注册: {task.func_name}")
                return False

            # 解析 cron 表达式
            trigger = self._parse_cron_expression(task.cron_expression)

            # 解析参数
            job_args = self._parse_args(task.args)
            job_kwargs = task.kwargs or {}

            job_id = task.id

            self._scheduler.add_job(
                func,
                trigger=trigger,
                id=job_id,
                name=task.name,
                args=job_args,
                kwargs=job_kwargs,
                max_instances=task.max_instances,
                misfire_grace_time=task.misfire_grace_time,
                replace_existing=True,
                enabled=task.enabled,
            )

            logger.info(f"任务已添加到调度器: {task.id} - {task.name}")
            return True

        except Exception as e:
            logger.error(f"添加任务失败: {task.id} - {e}")
            return False

    def remove_job(self, task_id: str) -> bool:
        """从调度器移除任务"""
        try:
            job = self._scheduler.get_job(task_id)
            if job:
                self._scheduler.remove_job(task_id)
                logger.info(f"任务已从调度器移除: {task_id}")
                return True
            return False
        except Exception as e:
            logger.error(f"移除任务失败: {task_id} - {e}")
            return False

    def pause_job(self, task_id: str) -> bool:
        """暂停任务"""
        try:
            job = self._scheduler.get_job(task_id)
            if job:
                self._scheduler.pause_job(task_id)
                logger.info(f"任务已暂停: {task_id}")
                return True
            return False
        except Exception as e:
            logger.error(f"暂停任务失败: {task_id} - {e}")
            return False

    def resume_job(self, task_id: str) -> bool:
        """恢复任务"""
        try:
            job = self._scheduler.get_job(task_id)
            if job:
                self._scheduler.resume_job(task_id)
                logger.info(f"任务已恢复: {task_id}")
                return True
            return False
        except Exception as e:
            logger.error(f"恢复任务失败: {task_id} - {e}")
            return False

    def run_job(self, task_id: str) -> bool:
        """立即运行任务"""
        try:
            job = self._scheduler.get_job(task_id)
            if job:
                self._scheduler.run_job(task_id)
                logger.info(f"任务已触发执行: {task_id}")
                return True
            return False
        except Exception as e:
            logger.error(f"触发任务失败: {task_id} - {e}")
            return False

    def get_job(self, task_id: str) -> Any:
        """获取任务"""
        return self._scheduler.get_job(task_id)

    def get_jobs(self) -> list:
        """获取所有任务"""
        return self._scheduler.get_jobs()

    def get_next_run_time(self, task_id: str) -> datetime | None:
        """获取任务下次运行时间"""
        job = self._scheduler.get_job(task_id)
        if job:
            return job.next_run_time
        return None

    def sync_tasks(self, tasks: list[ScheduledTask]) -> None:
        """同步任务列表到调度器"""
        if not self._running:
            logger.warning("调度器未启动，无法同步任务")
            return

        current_job_ids = {job.id for job in self._scheduler.get_jobs()}
        task_ids = {task.id for task in tasks}

        for job_id in current_job_ids - task_ids:
            self.remove_job(job_id)

        for task in tasks:
            if task.enabled:
                self.add_job(task)
            else:
                self.remove_job(task.id)

    def _parse_cron_expression(self, cron_expr: str) -> CronTrigger:
        """解析 Cron 表达式"""
        parts = cron_expr.strip().split()
        if len(parts) != 5:
            raise ValueError(f"Cron 表达式无效: {cron_expr}")

        minute, hour, day, month, day_of_week = parts
        return CronTrigger(
            minute=minute,
            hour=hour,
            day=day,
            month=month,
            day_of_week=day_of_week,
        )

    def _parse_args(self, args: str | None) -> tuple:
        """解析位置参数"""
        if not args:
            return ()
        try:
            parsed = json.loads(args)
            if isinstance(parsed, list):
                return tuple(parsed)
            return (parsed,)
        except json.JSONDecodeError:
            return ()

    def _on_job_executed(self, event) -> None:
        """任务执行完成的回调"""
        if self._log_repo is None:
            return

        try:
            log = TaskLog(
                task_id=event.job_id,
                task_name=event.job.name,
                status=LogStatus.SUCCESS,
            )
            log.finished_at = datetime.now().isoformat()
            if event.retval is not None:
                log.result = str(event.retval)[:500]
            self._log_repo.save(log)
            logger.info(f"任务执行完成: {event.job_id}")
        except Exception as e:
            logger.error(f"记录执行日志失败: {e}")

    def _on_job_error(self, event) -> None:
        """任务执行失败的回调"""
        if self._log_repo is None:
            return

        try:
            log = TaskLog(
                task_id=event.job_id,
                task_name=event.job.name,
                status=LogStatus.FAILED,
            )
            log.finished_at = datetime.now().isoformat()
            log.error_message = str(event.exception)[:500] if event.exception else "未知错误"
            self._log_repo.save(log)
            logger.error(f"任务执行失败: {event.job_id} - {event.exception}")
        except Exception as e:
            logger.error(f"记录错误日志失败: {e}")

    def _on_job_missed(self, event) -> None:
        """任务错过的回调"""
        if self._log_repo is None:
            return

        try:
            log = TaskLog(
                task_id=event.job_id,
                task_name=event.job.name,
                status=LogStatus.FAILED,
            )
            log.finished_at = datetime.now().isoformat()
            log.error_message = f"任务错过触发时间: {event.scheduled_run_time}"
            self._log_repo.save(log)
            logger.warning(f"任务错过触发: {event.job_id}")
        except Exception as e:
            logger.error(f"记录错过日志失败: {e}")


# ─────────────────────────────────────────────────────────────────────────────
# 预定义任务函数（已实现）
# ─────────────────────────────────────────────────────────────────────────────


def _get_project_root() -> Path:
    """获取项目根目录"""
    return Path(__file__).parent.parent.parent.parent.parent.parent


def cleanup_old_data() -> str:
    """清理过期数据任务"""
    logger.info("执行: 清理过期数据")
    deleted = 0
    errors = []

    # 1. 清理 DuckDB 中 60 天前的 K线数据
    try:
        import duckdb

        data_dir = _get_project_root() / "database" / "data"
        duckdb_files = list(data_dir.glob("*.duckdb"))
        for duck_file in duckdb_files[:3]:
            try:
                con = duckdb.connect(str(duck_file), read_only=True)
                tables = con.execute("SHOW TABLES").fetchall()
                for (tbl,) in tables:
                    if any(k in tbl.lower() for k in ["kline", "price", "daily", "bars"]):
                        cutoff = time.strftime("%Y-%m-%d", time.localtime(time.time() - 60 * 86400))
                        try:
                            cnt = con.execute(f"DELETE FROM {tbl} WHERE trade_date < ?", (cutoff,)).rowcount
                            deleted += cnt
                        except Exception as _exc:
                            logger.exception("Suppressed error in scheduler_engine")
                            pass
                con.close()
            except Exception as _exc:
                logger.exception("Suppressed error in scheduler_engine")
                pass
    except Exception as e:
        errors.append(f"DuckDB清理: {e}")

    # 2. 清理 __pycache__ 目录
    try:
        project_root = _get_project_root()
        pycache_dirs = list(project_root.rglob("__pycache__"))
        for pycache in pycache_dirs[:20]:
            try:
                shutil.rmtree(pycache)
                deleted += 1
            except Exception as _exc:
                logger.exception("Suppressed error in scheduler_engine")
                pass
    except Exception as e:
        errors.append(f"pycache清理: {e}")

    # 3. 清理旧日志
    try:
        from backend.core.logs import clean_old_logs

        log_result = clean_old_logs(days=30)
        deleted += (
            log_result.get("system_deleted", 0) + log_result.get("api_deleted", 0) + log_result.get("audit_deleted", 0)
        )
        logger.info(f"日志清理完成: {log_result}")
    except Exception as e:
        errors.append(f"日志清理: {e}")

    msg = f"清理完成: 删除 {deleted} 条/目录"
    if errors:
        msg += f", 错误: {'; '.join(errors[:3])}"
    logger.info(msg)
    return msg


def send_daily_report() -> str:
    """发送日报任务"""
    logger.info("执行: 发送日报")

    try:
        from backend.db.engine import get_engine

        engine = get_engine()
        report_lines = [
            f"每日量化报告 - {datetime.now().strftime('%Y-%m-%d')}",
            "=" * 40,
        ]

        with engine.connect() as conn:
            try:
                result = conn.execute("SELECT COUNT(*) FROM strategies WHERE created_at >= date('now')").fetchone()
                if result:
                    report_lines.append(f"今日新增策略: {result[0]}")
            except Exception as _exc:
                logger.exception("Suppressed error in scheduler_engine")
                pass

            try:
                result = conn.execute("SELECT COUNT(*) FROM backtest_runs WHERE created_at >= date('now')").fetchone()
                if result:
                    report_lines.append(f"今日回测运行: {result[0]}")
            except Exception as _exc:
                logger.exception("Suppressed error in scheduler_engine")
                pass

        report_text = "\n".join(report_lines)
        logger.warning(f"每日报告:\n{report_text}")

        return f"日报生成完成，共 {len(report_lines)} 行"

    except Exception as e:
        logger.error(f"日报生成失败: {e}")
        return f"日报生成失败: {e}"


def sync_external_data() -> str:
    """同步外部数据任务"""
    logger.info("执行: 同步外部数据")
    results = []

    # NOTE: beef_data_service 和 market_data_v2 模块已移除（2025-07-26）
    # 对应的数据同步任务已迁移到 DDD 域内的 collector/scheduler

    logger.info(f"同步结果: {'; '.join(results)}")
    return "同步完成: " + "; ".join(results)


def backup_database() -> str:
    """数据库备份任务"""
    logger.info("执行: 数据库备份")

    try:
        from backend.core.config import settings

        project_root = _get_project_root()
        backup_dir = project_root / "database" / "backups"
        backup_dir.mkdir(exist_ok=True)

        today = datetime.now().strftime("%Y%m%d")
        backups = []

        # scheduler.db 在 DB_DIR_SCHEDULER 下
        scheduler_db = settings.DB_DIR_SCHEDULER / "scheduler.db"
        if scheduler_db.exists():
            gz_path = backup_dir / f"scheduler_{today}.db.gz"
            with open(scheduler_db, "rb") as f_in:
                with gzip.open(gz_path, "wb", compresslevel=6) as f_out:
                    shutil.copyfileobj(f_in, f_out)
            backups.append(gz_path.name)
            logger.info(f"已备份: {gz_path.name}")

        # unified.db 在 DB_DIR_APP 下
        unified_db = settings.DB_DIR_APP / "unified.db"
        if unified_db.exists():
            gz_path = backup_dir / f"unified_{today}.db.gz"
            with open(unified_db, "rb") as f_in:
                with gzip.open(gz_path, "wb", compresslevel=6) as f_out:
                    shutil.copyfileobj(f_in, f_out)
            backups.append(gz_path.name)
            logger.info(f"已备份: {gz_path.name}")

        return f"备份完成: {len(backups)} 个数据库已压缩备份"

    except Exception as e:
        logger.error(f"备份失败: {e}")
        return f"备份失败: {e}"


def health_check() -> str:
    """健康检查任务"""
    logger.info("执行: 健康检查")
    checks = []

    # 1. 数据库连接检查
    try:
        from backend.db.engine import get_engine

        db_engine = get_engine()
        with db_engine.connect() as conn:
            conn.execute("SELECT 1")
        checks.append("数据库: OK")
    except Exception as e:
        checks.append(f"数据库: FAIL({e})")

    # 2. Gateway 健康检查
    try:
        from backend.core.gateway_manager import GatewayManager

        sessions = GatewayManager.list_sessions()
        healthy = sum(1 for s in sessions if GatewayManager.build_health_info(s).get("is_healthy"))
        checks.append(f"Gateway: {healthy}/{len(sessions)} 在线")
    except Exception as e:
        checks.append(f"Gateway: FAIL({e})")

    # 3. APScheduler 状态检查
    try:
        engine = APSchedulerEngine.get_instance()
        jobs = engine.get_jobs() if engine.is_running() else []
        checks.append(f"调度器: {len(jobs)} 任务")
    except Exception as e:
        checks.append(f"调度器: FAIL({e})")

    result = "; ".join(checks)
    logger.info(f"健康检查结果: {result}")

    if any("FAIL" in c for c in checks):
        logger.error(f"健康检查告警: {result}")

    return result


# 注册预定义任务函数
def register_builtin_tasks(engine: "APSchedulerEngine | None" = None) -> None:
    """注册预定义任务函数"""
    if engine is None:
        engine = APSchedulerEngine.get_instance()

    engine.register_task_func("cleanup_old_data", cleanup_old_data)
    engine.register_task_func("send_daily_report", send_daily_report)
    engine.register_task_func("sync_external_data", sync_external_data)
    engine.register_task_func("backup_database", backup_database)
    engine.register_task_func("health_check", health_check)


# ─────────────────────────────────────────────────────────────────────────────
# 便捷函数
# ─────────────────────────────────────────────────────────────────────────────


def get_scheduler_engine() -> "APSchedulerEngine":
    """获取调度引擎实例"""
    return APSchedulerEngine.get_instance()


def init_scheduler_engine(log_repo: TaskLogRepository | None = None) -> "APSchedulerEngine":
    """初始化调度引擎"""
    engine = APSchedulerEngine(log_repo=log_repo)
    register_builtin_tasks(engine)
    return engine
