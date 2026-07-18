"""
应用生命周期管理模块
管理 FastAPI 应用的启动和关闭流程
"""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import FastAPI

from backend.core.cache import CacheManager
from backend.core.cache_config import get_cache_config

if TYPE_CHECKING:
    from backend.src.apps.scheduler.infrastructure.scheduler_engine import APSchedulerEngine

logger = logging.getLogger(__name__)

# 全局 APSchedulerEngine 实例（lifespan 管理生命周期）
_scheduler_engine = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    应用启动/关闭生命周期

    Startup 流程：
    1. 日志配置（已在 main.py 顶部完成）
    2. 数据库初始化
    3. 缓存初始化
    4. APScheduler 调度器启动（统一，含量化告警任务）
    5. 遗留调度线程启动（爬虫等 beef_crawler 任务）

    Shutdown 流程：
    1. APScheduler 调度器关闭
    2. 遗留调度线程关闭
    """
    global _scheduler_engine

    logger.info("[START] 启动统一后端 API...")

    # 数据库初始化
    from backend.core.db_init import init_all_databases

    init_all_databases()

    # 注册所有已知数据库到 DatabaseRegistry（统一连接管理）
    from backend.db.db_init import register_all_databases

    register_all_databases()

    # 缓存初始化 → 存入 app.state（通过 app_state.get_cache_manager() 访问）
    cache_config = get_cache_config()
    app.state.cache_manager = CacheManager(cache_config)

    # ── Insight 模型注册器预加载（避免首请求卡在 statsmodels 导入）───────
    try:
        from backend.services.market_insight.registry import insight_registry

        insight_registry.autodiscover()
        logger.info("Insight 模型注册器预加载完成：%d 个模型", len(insight_registry.list_models()))
    except Exception as _exc:
        logger.warning("Insight 模型注册器预加载失败（不影响启动）: %s", _exc)

    # ── APScheduler 统一调度器 ──────────────────────────────────────────────
    from backend.src.apps.scheduler.application.services import SchedulerService
    from backend.src.apps.scheduler.infrastructure.repositories import (
        InMemoryTaskLogRepository,
        SQLiteTaskRepository,
    )
    from backend.src.apps.scheduler.infrastructure.scheduler_engine import (
        APSchedulerEngine,
        register_builtin_tasks,
    )

    # 注册预定义任务函数
    _scheduler_engine = APSchedulerEngine.get_instance()
    register_builtin_tasks(_scheduler_engine)

    # 注册旧版调度任务（爬虫、健康检查）到 APScheduler
    _register_legacy_tasks(_scheduler_engine)

    # 注册海运运价采集定时任务
    _register_shipping_scheduler(_scheduler_engine)

    # 启动调度器
    _scheduler_engine.start()
    logger.info("[OK] APScheduler 调度器已启动")

    # 同步数据库中的任务到调度器
    try:
        task_repo = SQLiteTaskRepository()
        log_repo = InMemoryTaskLogRepository()
        service = SchedulerService(task_repo, log_repo)
        service.set_engine(_scheduler_engine)
        synced = service.sync_tasks_to_scheduler()
        logger.info(f"[OK] 已同步 {synced} 个任务到 APScheduler")
    except Exception as e:
        logger.warning(f"任务同步失败（可跳过）: {e}")

    # 存入 app.state 供其他模块使用
    app.state.scheduler_engine = _scheduler_engine

    # ── 后台任务队列 ──────────────────────────────────────────────────────────
    from backend.core.tasks.task_runner import start_task_workers

    await start_task_workers(app)

    # ── 遗留调度线程（beef_crawler 等外部爬虫，已禁用自动启动）────────
    # start_legacy_schedulers()  # ← 已禁用，避免后端启动时自动拉起 Chrome 浏览器自动化
    _legacy_schedulers_started = False

    logger.info("[OK] 统一后端 API 启动完成（端口 8002）")

    yield

    # 关闭流程
    logger.info("🛑 Shutting down...")

    # APScheduler 关闭
    if _scheduler_engine is not None:
        _scheduler_engine.shutdown(wait=True)

    # 后台任务队列关闭
    from backend.core.tasks.task_runner import stop_task_workers

    await stop_task_workers(app)

    # 遗留调度线程关闭（仅当启动时成功启动了遗留调度器）
    if _legacy_schedulers_started:
        from backend.core.scheduler_init import stop_legacy_schedulers

        stop_legacy_schedulers()

    # 关闭数据库注册表连接池
    from backend.db.db_init import registry as db_registry

    db_registry.dispose_all()
    logger.warning("[OK] 已关闭")


def _register_legacy_tasks(engine: "APSchedulerEngine") -> None:
    """注册旧版调度任务到 APScheduler（作为统一调度的一部分）"""
    # 注册爬虫调度任务包装函数
    engine.register_task_func("run_crawler_scheduler", _crawler_scheduler_task)
    engine.register_task_func("run_health_check", _health_check_task)
    logger.info("已注册旧版调度任务到 APScheduler")


def _register_shipping_scheduler(engine: "APSchedulerEngine") -> None:
    """注册海运运价采集定时任务到 APScheduler。

    直接调用 scheduler.py 中的 setup_shipping_scheduler，
    传入底层 AsyncIOScheduler 实例。
    """
    try:
        from backend.src.apps.shipping.infrastructure.scheduler import (
            setup_shipping_scheduler,
        )

        # APSchedulerEngine 内部的 _scheduler 是 AsyncIOScheduler 实例
        setup_shipping_scheduler(engine._scheduler)
        logger.info("[OK] 海运运价采集定时任务已注册")
    except Exception as exc:
        logger.warning("海运运价采集定时任务注册失败（可跳过）: %s", exc)


async def _crawler_scheduler_task() -> str:
    """爬虫调度任务（包装旧版实现）"""
    try:
        from backend.crawlers.scheduler import crawler_scheduler

        # 确保 Cattle Global 任务已注册（首次调用或配置变更后）
        crawler_scheduler.setup_cattle_global_jobs()

        # 执行爬虫调度逻辑
        crawler_scheduler.run_schedule_cycle()
        return "爬虫调度执行完成"
    except Exception as e:
        logger.error(f"爬虫调度任务执行失败: {e}")
        return f"爬虫调度任务失败: {e}"


async def _health_check_task() -> str:
    """健康检查任务"""
    try:
        # Gateway 健康检查
        from backend.core.gateway_manager import GatewayManager

        sessions = GatewayManager.list_sessions()
        if sessions:
            healthy = sum(1 for s in sessions if GatewayManager.build_health_info(s).get("is_healthy"))
            logger.info(f"健康检查: {healthy}/{len(sessions)} 网关在线")

        # 数据库连接检查
        from backend.db.registry import registry

        stats = registry.get_all_stats()
        db_stats = stats.get("databases", stats) if isinstance(stats, dict) else {}
        unhealthy = [k for k, v in db_stats.items() if not v.get("engine_ready", True)]
        if unhealthy:
            logger.warning(f"数据库异常: {unhealthy}")

        return "健康检查完成，所有服务正常"
    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        return f"健康检查失败: {e}"
