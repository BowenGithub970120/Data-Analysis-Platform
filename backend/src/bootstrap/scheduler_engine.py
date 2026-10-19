"""
APScheduler 调度引擎（精简版）

从 backend.src.apps.scheduler 提取核心引擎，移除了 ScheduledTask/TaskLog/Repository
等仅服务于 CRUD API 的领域层依赖。仅保留:
- APSchedulerEngine: 调度器引擎核心
- register_builtin_tasks: 预置任务函数注册
- cleanup_old_data / send_daily_report / sync_external_data / backup_database / health_check

用于 lifespan.py 和 scheduler_init.py 的爬虫调度、健康检查等实际业务需求。
"""

import gzip
import logging
import os
import shutil
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED, EVENT_JOB_MISSED
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from backend.src.shared.core.config import settings
from backend.src.shared.core.paths import DATA_DIR

logger = logging.getLogger(__name__)

#: K01：调度器 jobstore 开关（memory = 现状进程内；sqlalchemy = 持久化到 scheduler.db）。
#: 语义与 process_role/jobs.backend 同构：大小写敏感、None 合法默认、非法响亮降级。
JOBSTORE_ENV_KEY = "SCHEDULER_JOBSTORE"
JOBSTORE_MEMORY = "memory"
JOBSTORE_SQLALCHEMY = "sqlalchemy"


def parse_jobstore(raw: str | None) -> tuple[str, bool]:
    """纯函数：None → (memory, True)；精确 token 合法；其余（含 ""）→ (memory, False)。"""
    if raw is None:
        return JOBSTORE_MEMORY, True
    if raw in (JOBSTORE_MEMORY, JOBSTORE_SQLALCHEMY):
        return raw, True
    return JOBSTORE_MEMORY, False


def _resolve_jobstore() -> str:
    raw = settings.SCHEDULER_JOBSTORE
    store_kind, valid = parse_jobstore(raw)
    if not valid:
        logger.error(
            "[Scheduler] %s 取值非法：%r —— 合法取值只有 memory | sqlalchemy。已回落 memory。",
            JOBSTORE_ENV_KEY,
            raw,
        )
    return store_kind


def _build_jobstores() -> dict:
    """sqlalchemy 模式返回 jobstore 字典；memory 模式返回**空 dict**（= 现状，无持久化）。

    持久化目标 = data/scheduler/scheduler.db（与 worker_jobs 同库不同表，
    表 apscheduler_jobs 由 APScheduler 自建自管 —— 该表**不**走 migrations/，
    因为它的 DDL 归第三方库所有；ddl_drift_check 不受审它）。

    **为什么 memory 模式不能返回 None（J05 阻塞项，已实证）**：
    APScheduler 的 ``BaseScheduler.configure`` 会把关键字参数原样塞进 config，
    随后 ``_configure`` 执行 ``config.get("jobstores", {}).items()`` ——
    显式传 ``jobstores=None`` 时 key 存在且值为 None，默认值 ``{}`` **不会生效**，
    直接 ``AttributeError: 'NoneType' object has no attribute 'items'``。
    实测 apscheduler 3.10.4 与 3.11.2 **都会崩**；传 ``{}`` 两者都正常，语义等价
    （没有持久化 jobstore）。后果：``APSchedulerEngine.get_instance()`` 必抛异常，
    调度进程（``python -m backend.scheduler_main``）**一行都跑不起来**。
    """
    if _resolve_jobstore() != JOBSTORE_SQLALCHEMY:
        return {}
    from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore

    url = f"sqlite:///{(DATA_DIR / 'scheduler' / 'scheduler.db').as_posix()}"
    logger.info("[Scheduler] jobstore=sqlalchemy（%s）—— 任务跨重启持久化", url)
    return {"default": SQLAlchemyJobStore(url=url)}


from backend.src.shared.core.paths import BACKEND_DIR  # noqa: E402


class APSchedulerEngine:
    """APScheduler 调度引擎（精简版）"""

    _instance: "APSchedulerEngine | None" = None

    def __init__(self):
        self._jobstores = _build_jobstores()  # K01：{} = memory（现状）；非空 dict = 持久化
        self._scheduler = AsyncIOScheduler(
            timezone="Asia/Shanghai",
            jobstores=self._jobstores,
            job_defaults={
                "coalesce": True,
                "max_instances": 1,
                "misfire_grace_time": 300,
            },
        )
        self._task_funcs: dict[str, Callable] = {}
        self._running = False

        self._scheduler.add_listener(self._on_job_executed, EVENT_JOB_EXECUTED)
        self._scheduler.add_listener(self._on_job_error, EVENT_JOB_ERROR)
        self._scheduler.add_listener(self._on_job_missed, EVENT_JOB_MISSED)

    @classmethod
    def get_instance(cls) -> "APSchedulerEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset_instance(cls) -> None:
        if cls._instance is not None:
            cls._instance.shutdown(wait=False)
            cls._instance = None

    def register_task_func(self, func_name: str, func: Callable) -> None:
        self._task_funcs[func_name] = func
        logger.info("注册任务函数: %s", func_name)

    @property
    def running(self) -> bool:
        return self._scheduler.running

    def start(self) -> None:
        if not self._scheduler.running:
            self._scheduler.start()
            self._running = True
            logger.info("APScheduler 调度器已启动")

    def shutdown(self, wait: bool = True) -> None:
        if self._scheduler.running:
            self._scheduler.shutdown(wait=wait)
            self._running = False
            logger.info("APScheduler 调度器已关闭")

    def is_running(self) -> bool:
        return self._scheduler.running

    def get_jobs(self) -> list:
        return self._scheduler.get_jobs()

    def get_job(self, job_id: str) -> Any:
        return self._scheduler.get_job(job_id)

    def add_job_raw(
        self,
        func: Callable,
        trigger: CronTrigger,
        job_id: str,
        name: str = "",
        replace_existing: bool = True,
        misfire_grace_time: int = 3600,
        coalesce: bool = True,
    ) -> None:
        """注册定时任务。

        misfire_grace_time / coalesce 默认为 3600s / True：本项目的定时任务是
        进程内 APScheduler（无持久化 jobstore），进程在触发点没运行则任务会被
        直接丢弃。这两个参数让它"事后 1 小时内启动仍补跑一次、多次积压只跑一次"，
        避免"以为有定时任务、实际从未跑过"。
        """
        self._scheduler.add_job(
            func,
            trigger=trigger,
            id=job_id,
            name=name or job_id,
            replace_existing=replace_existing,
            misfire_grace_time=misfire_grace_time,
            coalesce=coalesce,
        )

    def _on_job_executed(self, event) -> None:
        logger.info("任务执行完成: %s", event.job_id)

    def _on_job_error(self, event) -> None:
        logger.error("任务执行失败: %s - %s", event.job_id, event.exception)

    def _on_job_missed(self, event) -> None:
        logger.warning("任务错过触发: %s (scheduled: %s)", event.job_id, event.scheduled_run_time)


# ─────────────────────────────────────────────────────────────────────────────
# 预定义任务函数
# ─────────────────────────────────────────────────────────────────────────────


def _get_project_root() -> Path:
    return BACKEND_DIR


def cleanup_old_data() -> str:
    """清理过期数据任务"""
    logger.info("执行: 清理过期数据")
    deleted = 0
    errors = []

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

    try:
        from backend.src.shared.core.logs import clean_old_logs

        log_result = clean_old_logs(days=30)
        deleted += (
            log_result.get("system_deleted", 0) + log_result.get("api_deleted", 0) + log_result.get("audit_deleted", 0)
        )
        logger.info("日志清理完成: %s", log_result)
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
        from backend.src.db.engine import get_engine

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
        logger.warning("每日报告:\n%s", report_text)
        return f"日报生成完成，共 {len(report_lines)} 行"
    except Exception as e:
        logger.error("日报生成失败: %s", e)
        return f"日报生成失败: {e}"


def sync_external_data() -> str:
    """同步外部数据任务（已废弃，数据同步迁移至 DDD collector/scheduler）"""
    logger.info("执行: 同步外部数据（已废弃）")
    return "同步完成: 无操作（已迁移至 DDD 域）"


def backup_database() -> str:
    """数据库备份任务"""
    logger.info("执行: 数据库备份")
    try:
        # 备份根（2026-10-19 迁出仓库）：与 backup_sqlite.py 同源读 ART_DB_BACKUP_DIR。
        # 硬编码 <repo>/database/backups 会在备份已迁走后于项目内重建同名目录，
        # 使「仓库内无备份」这条约定失效（备份又回流进工作区）。
        backup_dir = Path(os.environ.get("ART_DB_BACKUP_DIR") or (Path.home() / "Desktop" / "ART-db-backups"))
        backup_dir.mkdir(parents=True, exist_ok=True)
        today = datetime.now().strftime("%Y%m%d")
        backups = []

        scheduler_db = _get_project_root() / "data" / "scheduler" / "scheduler.db"
        if scheduler_db.exists():
            gz_path = backup_dir / f"scheduler_{today}.db.gz"
            with open(scheduler_db, "rb") as f_in:
                with gzip.open(gz_path, "wb", compresslevel=6) as f_out:
                    shutil.copyfileobj(f_in, f_out)
            backups.append(gz_path.name)
            logger.info("已备份: %s", gz_path.name)

        unified_db = _get_project_root() / "data" / "app" / "unified.db"
        if unified_db.exists():
            gz_path = backup_dir / f"unified_{today}.db.gz"
            with open(unified_db, "rb") as f_in:
                with gzip.open(gz_path, "wb", compresslevel=6) as f_out:
                    shutil.copyfileobj(f_in, f_out)
            backups.append(gz_path.name)
            logger.info("已备份: %s", gz_path.name)

        return f"备份完成: {len(backups)} 个数据库已压缩备份"
    except Exception as e:
        logger.error("备份失败: %s", e)
        return f"备份失败: {e}"


def health_check() -> str:
    """健康检查任务"""
    logger.info("执行: 健康检查")
    checks = []
    try:
        from backend.src.db.engine import get_engine

        db_engine = get_engine()
        with db_engine.connect() as conn:
            conn.execute("SELECT 1")
        checks.append("数据库: OK")
    except Exception as e:
        checks.append(f"数据库: FAIL({e})")
    try:
        from backend.src.bootstrap.gateway_manager import GatewayManager

        sessions = GatewayManager.list_sessions()
        healthy = sum(1 for s in sessions if GatewayManager.build_health_info(s).get("is_healthy"))
        checks.append(f"Gateway: {healthy}/{len(sessions)} 在线")
    except Exception as e:
        checks.append(f"Gateway: FAIL({e})")
    try:
        engine = APSchedulerEngine.get_instance()
        jobs = engine.get_jobs() if engine.is_running() else []
        checks.append(f"调度器: {len(jobs)} 任务")
    except Exception as e:
        checks.append(f"调度器: FAIL({e})")
    result = "; ".join(checks)
    logger.info("健康检查结果: %s", result)
    if any("FAIL" in c for c in checks):
        logger.error("健康检查告警: %s", result)
    return result


def register_builtin_tasks(engine: "APSchedulerEngine | None" = None) -> None:
    """注册预定义任务函数"""
    if engine is None:
        engine = APSchedulerEngine.get_instance()
    engine.register_task_func("cleanup_old_data", cleanup_old_data)
    engine.register_task_func("send_daily_report", send_daily_report)
    engine.register_task_func("sync_external_data", sync_external_data)
    engine.register_task_func("backup_database", backup_database)
    engine.register_task_func("health_check", health_check)


def get_scheduler_engine() -> "APSchedulerEngine":
    return APSchedulerEngine.get_instance()


def init_scheduler_engine() -> "APSchedulerEngine":
    engine = APSchedulerEngine()
    register_builtin_tasks(engine)
    return engine
