"""
遗留调度器管理模块
统一管理 industry_news_crawler 等外部爬虫的启动和停止。

注意：量化告警调度器（AlertScheduler）已于 2026-05-21 完成迁移，
      现由 APScheduler（APSchedulerEngine）统一管理。
      本模块仅保留暂无法纳入 APScheduler 的外部爬虫任务。
"""

import logging

from backend.src.shared.core.paths import BACKEND_DIR

logger = logging.getLogger(__name__)


def start_legacy_schedulers() -> None:
    """
    启动遗留调度线程（industry_news_crawler 等外部爬虫）。

    说明：
    - 爬虫定时调度线程
    - 牛肉文章爬虫调度器
    - 牛肉海关监听调度器
    """
    _start_crawler_scheduler()
    _start_article_scheduler()
    _start_monitor_scheduler()


def stop_legacy_schedulers() -> None:
    """停止遗留调度线程"""
    # 爬虫调度线程
    try:
        from backend.src.apps.business_crawler.application.scheduler import crawler_scheduler

        crawler_scheduler.stop_schedule_thread()
    except Exception as _exc:
        logger.exception("Suppressed error in scheduler_init")
        pass

    # 牛肉文章爬虫调度器
    try:
        from backend.src.apps.industry_news_crawler.application.scheduling import article_scheduler

        article_scheduler.shutdown_scheduler()
    except Exception as _exc:
        logger.exception("Suppressed error in scheduler_init")
        pass

    # 牛肉海关监听调度器
    try:
        from backend.src.apps.industry_news_crawler.application.scheduling import monitor_scheduler

        monitor_scheduler.shutdown_scheduler()
    except Exception as _exc:
        logger.exception("Suppressed error in scheduler_init")
        pass


def _start_crawler_scheduler() -> None:
    """启动爬虫定时调度线程"""
    try:
        from backend.src.apps.business_crawler.application.scheduler import crawler_scheduler

        crawler_scheduler.start_schedule_thread()
        logger.warning("[OK] 爬虫定时调度线程已启动")
    except Exception as e:
        logger.warning(f"爬虫调度线程启动失败（可跳过）: {e}")


def _start_article_scheduler() -> None:
    """启动牛肉文章爬虫调度器"""
    import contextlib

    try:
        from backend.src.apps.industry_news_crawler.application.scheduling import article_scheduler
        from backend.src.apps.industry_news_crawler.infrastructure.persistence.database import get_scheduler_config

        sched_cfg = {}
        with contextlib.suppress(Exception):
            sched_cfg = get_scheduler_config() or {}

        article_scheduler.start_scheduler(
            bool(sched_cfg.get("enabled", True)),
            int(sched_cfg.get("interval_hours", 6)),
        )
        logger.warning("[OK] 牛肉文章爬虫调度器已启动")
    except Exception as e:
        logger.warning(f"牛肉文章爬虫调度器启动失败（可跳过）: {e}")


def _start_monitor_scheduler() -> None:
    """启动牛肉海关监听调度器"""
    import contextlib

    try:
        from backend.src.apps.industry_news_crawler.application.scheduling import monitor_scheduler
        from backend.src.apps.industry_news_crawler.infrastructure.persistence.database import (
            get_monitor_schedule_config,
        )

        # 启动前清理残留的 running 状态（后端重启后旧进程已死，但 DB 里 running 仍为 1）
        with contextlib.suppress(Exception):
            from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules import get_conn
            from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.monitor_db import (
                reset_monitor_progress,
            )

            # 确保 monitor_progress 表存在（ORM init_all_tables 可能尚未执行）
            with get_conn() as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS monitor_progress (
                        id              INTEGER PRIMARY KEY CHECK (id = 1),
                        cifer_running   INTEGER DEFAULT 0,
                        cifer_progress  REAL DEFAULT 0,
                        cifer_current_page INTEGER DEFAULT 0,
                        cifer_total_pages INTEGER DEFAULT 0,
                        meat_running    INTEGER DEFAULT 0,
                        meat_progress   REAL DEFAULT 0,
                        meat_current_page INTEGER DEFAULT 0,
                        meat_total_pages INTEGER DEFAULT 0,
                        suspended_running INTEGER DEFAULT 0,
                        suspended_progress REAL DEFAULT 0,
                        suspended_current_page INTEGER DEFAULT 0,
                        suspended_total_pages INTEGER DEFAULT 0,
                        updated_at      TEXT DEFAULT (datetime('now','localtime'))
                    )
                """)
                conn.execute("INSERT OR IGNORE INTO monitor_progress(id) VALUES(1)")
                conn.commit()

            for _key in ("cifer", "meat", "suspended"):
                reset_monitor_progress(_key)
            logger.info("已清理残留的 monitor running 状态")

        mon_cfg = {}
        with contextlib.suppress(Exception):
            mon_cfg = get_monitor_schedule_config() or {}

        monitor_scheduler.start_scheduler(mon_cfg)
        logger.warning("[OK] 牛肉海关监听调度器已启动")
    except Exception as e:
        logger.warning(f"牛肉海关监听调度器启动失败（可跳过）: {e}")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Cattle Global 定时调度 (APScheduler)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def init_cattle_global_scheduler(scheduler) -> None:
    """注册 cattle_global 全量采集定时调度到 APScheduler。

    每天凌晨 2:00 触发一次全量采集（fire-and-forget 模式），
    不等待结果，与 fetch-all 端点的模式一致。

    Args:
        scheduler: APSchedulerEngine 实例
    """

    import asyncio
    import sys

    from apscheduler.triggers.cron import CronTrigger

    # 🔧 E02b 收口（2026-09-27）：补 enabled 门控，与 business_crawler 的
    # setup_cattle_global_jobs 一致——config.cattle_global.enabled=false 时跳过注册，
    # 真正尊重配置。此前该路径无视开关，配置关了仍每天 02:00 实跑全量采集。
    try:
        from backend.src.apps.business_crawler.infrastructure.config import load_config

        _cg_enabled = bool(load_config().get("cattle_global", {}).get("enabled", False))
    except Exception:
        logger.exception("读取 cattle_global 配置失败，默认禁用 02:00 全量调度")
        _cg_enabled = False
    if not _cg_enabled:
        logger.info("[cattle_global] 调度已禁用（config cattle_global.enabled=false），跳过 02:00 全量采集注册")
        return

    async def _cattle_global_daily_fetch() -> None:
        """Cattle Global 每日全量采集任务（E02b：subprocess 调独立采集入口）。

        旧实现：直接在本进程内调 ``FetchAllHandler.handle_async``（采集与 API 进程
        耦合，占用 API 线程池/事件循环，且采集异常会拖垮 API 进程）。

        新实现（E02b）：通过 ``asyncio.create_subprocess_exec`` 拉起
        ``python -m backend.src.apps.crawler.cattle_global`` —— 即 E02a 造壳的
        「独立采集入口」。该入口与 API 内的 fetch-all **严格同源**（同一
        ``FetchAllHandler`` / 同一 ``job_manager`` / 同一 ``build_service``），
        只是跑在独立子进程里、把这一轮跑完。

        行为等价性（E02c 对拍）：子进程与旧进程内路径走的是**同一套编排代码**，
        采集的数据源集合、job 状态语义完全一致；并发互斥仍由子进程内
        ``is_any_running(kind="fetch_all")`` 的 409 拦截保证，不会双跑。
        API 进程只负责拉起子进程、读返回码、记日志，不再承载采集本身。
        """
        cmd = [sys.executable, "-m", "backend.src.apps.crawler.cattle_global"]
        logger.info("[cattle_global] 定时采集触发：subprocess 调独立采集入口 %s", " ".join(cmd))
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
            stdout, _ = await proc.communicate()
            log = (stdout or b"").decode("utf-8", "replace").strip()
            if log:
                for line in log.splitlines():
                    logger.info("[cattle_global][subprocess] %s", line)
            if proc.returncode == 0:
                logger.info("Cattle Global 每日定时采集（subprocess）完成 (exit=0)")
            else:
                logger.error("Cattle Global 每日定时采集 subprocess 异常 exit=%s", proc.returncode)
        except FileNotFoundError:
            logger.error("Cattle Global 每日定时采集失败：找不到 python 解释器 %s", sys.executable)
        except Exception:
            logger.exception("Cattle Global 每日定时采集 subprocess 执行失败")

    try:
        scheduler._scheduler.add_job(  # noqa: SLF001
            _cattle_global_daily_fetch,
            trigger=CronTrigger(hour=2, minute=0),
            id="cattle_global_daily_fetch",
            name="Cattle Global 每日全量采集",
            replace_existing=True,
            # 进程在 02:00 未运行时，事后 1 小时内启动仍补跑一次；多次积压只跑一次
            misfire_grace_time=3600,
            coalesce=True,
        )
        logger.info("[OK] Cattle Global 每日定时采集已注册 (每天 02:00)")
    except Exception:
        logger.exception("Cattle Global 定时调度注册失败")


def init_cattle_global_freshness_scheduler(scheduler) -> None:
    """注册 cattle_global 每日新鲜度监控到 APScheduler。

    每天凌晨 3:00 触发 freshness_scan（错开 02:00 全量采集窗口）。
    freshness_scan 是同步 CLI（全库扫描约 6s），用子进程执行避免阻塞
    AsyncIOScheduler 事件循环；退出码 0=OK / 1=CRIT / 2=脚本错误。
    命令行手动入口保留（与调度同一脚本）：
        python -m backend.src.apps.crawler.cattle_global.scripts.freshness_scan

    Args:
        scheduler: APSchedulerEngine 实例
    """
    import asyncio
    import sys

    from apscheduler.triggers.cron import CronTrigger

    _project_root = BACKEND_DIR
    _py = sys.executable or "python"

    async def _run_freshness_scan_daily() -> None:
        """每日新鲜度扫描（子进程执行，日志走 logger，不改采集主链路）。"""
        try:
            proc = await asyncio.create_subprocess_exec(
                _py,
                "-m",
                "backend.src.apps.crawler.cattle_global.scripts.freshness_scan",
                cwd=str(_project_root),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            _stdout, stderr = await proc.communicate()
            if proc.returncode == 0:
                logger.info("Cattle Global 每日新鲜度扫描完成 (exit=0)")
            else:
                logger.error(
                    "Cattle Global 每日新鲜度扫描异常 exit=%s: %s",
                    proc.returncode,
                    (stderr or b"").decode(errors="replace")[:800],
                )
        except Exception:
            logger.exception("Cattle Global 每日新鲜度扫描执行失败")

    try:
        scheduler._scheduler.add_job(  # noqa: SLF001
            _run_freshness_scan_daily,
            trigger=CronTrigger(hour=3, minute=0),
            id="cattle_global_freshness_scan",
            name="Cattle Global 每日新鲜度扫描",
            replace_existing=True,
            misfire_grace_time=3600,
            coalesce=True,
        )
        logger.info("[OK] Cattle Global 每日新鲜度扫描已注册 (每天 03:00)")
    except Exception:
        logger.exception("Cattle Global 新鲜度扫描调度注册失败")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# logs.db 保留期清理 (APScheduler)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

#: 总开关（默认开启）。排查「日志怎么少了」时先看这个变量。
LOGS_RETENTION_ENABLED_ENV = "LOGS_RETENTION_ENABLED"

#: 覆盖保留期天数（留空则用 prune_logs.py 内的分档值：api 30 / monitor·system 90 / …）
LOGS_RETENTION_DAYS_ENV = "LOGS_RETENTION_DAYS"

#: 保留最近几份备份（透传给 prune_logs.py 的 --keep-backups）
LOGS_RETENTION_KEEP_BACKUPS_ENV = "LOGS_RETENTION_KEEP_BACKUPS"


def init_logs_retention_scheduler(scheduler) -> None:
    """注册 logs.db 保留期清理到 APScheduler（每周日 04:00）。

    执行 ``scripts/prune_logs.py --apply --vacuum``，错开 02:00 全量采集与
    03:00 新鲜度扫描两个窗口。

    为什么用**子进程**而不是进程内调用：

    * 清理要先整库备份（148MB 磁盘 IO）再 VACUUM（独占锁库 + 重写整个文件）。
      在 AsyncIOScheduler 的事件循环里做这两件事会**卡住所有定时任务与
      正在服务的请求**，而子进程天然隔离。
    * 脚本崩溃不会带走调度器；退出码可直接判成败
      （``prune_logs.py``：0=OK / 1=库不存在 / 2=参数错误）。

    可通过环境变量调整（见上方三个常量）：关闭、改保留期、改备份份数。
    备份轮转是**必须**的 —— 否则每周 148MB 备份会把磁盘吃光。

    Args:
        scheduler: APSchedulerEngine 实例
    """
    import asyncio
    import sys

    from apscheduler.triggers.cron import CronTrigger

    from backend.src.shared.core.config import settings

    if not settings.LOGS_RETENTION_ENABLED:
        logger.info("[SKIP] logs.db 保留期清理已禁用（LOGS_RETENTION_ENABLED != true）")
        return

    script = BACKEND_DIR / "scripts" / "prune_logs.py"
    _py = sys.executable or "python"

    async def _run_logs_retention() -> None:
        """logs.db 保留期清理（子进程执行，不阻塞事件循环）。"""
        cmd = [_py, str(script), "--apply", "--vacuum"]
        if settings.LOGS_RETENTION_DAYS is not None:
            cmd += ["--days", str(settings.LOGS_RETENTION_DAYS)]
        if settings.LOGS_RETENTION_KEEP_BACKUPS is not None:
            cmd += ["--keep-backups", str(settings.LOGS_RETENTION_KEEP_BACKUPS)]

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
            out, _ = await proc.communicate()
            text = (out or b"").decode("utf-8", errors="replace").strip()
            if proc.returncode == 0:
                logger.info("logs.db 保留期清理完成 (exit=0)\n%s", text)
            else:
                logger.warning("logs.db 保留期清理异常 exit=%s\n%s", proc.returncode, text)
        except Exception:
            logger.exception("logs.db 保留期清理任务执行失败")

    try:
        scheduler._scheduler.add_job(  # noqa: SLF001
            _run_logs_retention,
            trigger=CronTrigger(day_of_week="sun", hour=4, minute=0),
            id="logs_retention_weekly",
            name="logs.db 保留期清理",
            replace_existing=True,
            # 关键：本任务此前无 misfire_grace_time/coalesce，而它固定在周日 04:00
            # —— 只要那个时刻进程没开，任务就被直接丢弃且永不补跑（失败只落一条 warning）。
            # 现在改为：事后 1 小时内启动补跑一次，多次积压合并成一次。
            misfire_grace_time=3600,
            coalesce=True,
        )
        logger.info("[OK] logs.db 保留期清理已注册 (每周日 04:00, misfire=3600s, coalesce)")
    except Exception:
        logger.exception("logs.db 保留期清理调度注册失败")
