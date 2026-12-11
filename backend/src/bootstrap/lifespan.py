"""
应用生命周期管理模块
管理 FastAPI 应用的启动和关闭流程
"""

import logging
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import FastAPI

from backend.src.shared.core.cache import CacheManager
from backend.src.shared.core.cache_config import get_cache_config
from backend.src.shared.core.config import settings

if TYPE_CHECKING:
    from backend.src.bootstrap.scheduler_engine import APSchedulerEngine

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
    5. 遗留调度线程启动（爬虫等 industry_news_crawler 任务）

    Shutdown 流程：
    1. APScheduler 调度器关闭
    2. 遗留调度线程关闭
    """
    global _scheduler_engine

    logger.info("[START] 启动统一后端 API...")

    # 数据库初始化
    from backend.src.bootstrap.db_init import init_all_databases

    init_all_databases()

    # 安装 system_logs DB handler（将 WARNING+ 日志写入 system_logs 表）
    from backend.src.shared.core.logs import install_system_log_handler

    install_system_log_handler()

    # 注册所有已知数据库到 DatabaseRegistry（统一连接管理）
    from backend.src.db.db_init import register_all_databases

    register_all_databases()

    # ── 权限模块注入 Supabase client（2026-11-02）────────────────────────────
    # 此前生产代码**从未**调用 set_supabase_client → 权限装饰器查授权时恒拿到
    # 空集，任何非 super 用户对已注册 perm_key 一律 403（授权链路形同虚设）。
    # 这里在启动期注入一次，之后由 permissions 模块的 5 分钟内存缓存兜住读放大。
    try:
        from backend.src.shared.core.helpers import get_supabase
        from backend.src.shared.core.permissions import set_supabase_client

        set_supabase_client(get_supabase())
        logger.info("[OK] 权限模块已注入 Supabase client（角色按钮权限查询可用）")
    except Exception as _exc:
        # 注入失败不阻断启动：权限判定会退回代码内角色基线（PERM_ROLE_GRANTS）
        logger.warning("[permissions] 注入 Supabase client 失败（授权数据不可用，回退到角色基线）: %s", _exc)

    # 缓存初始化 → 存入 app.state（通过 app_state.get_cache_manager() 访问）
    cache_config = get_cache_config()
    app.state.cache_manager = CacheManager(cache_config)

    # ── Insight 模型注册器预加载（避免首请求卡在 statsmodels 导入）───────
    try:
        from backend.src.apps.market_insight.domain.registry import insight_registry

        insight_registry.autodiscover()
        logger.info("Insight 模型注册器预加载完成：%d 个模型", len(insight_registry.list_models()))
    except Exception as _exc:
        logger.warning("Insight 模型注册器预加载失败（不影响启动）: %s", _exc)

    # ── APScheduler 统一调度器（J01 PROCESS_ROLE 门）────────────────────────
    # 默认角色 all = 现状（API 进程内启动调度器，逐行等价）；
    # 角色为 api 时跳过 —— 调度由独立进程（python -m backend.scheduler_main）承担。
    from backend.src.shared.core.process_role import get_role, should_start_scheduler_in_api

    _process_role = get_role()
    if should_start_scheduler_in_api(_process_role):
        from backend.src.bootstrap.scheduler_engine import APSchedulerEngine, register_builtin_tasks

        # 注册预定义任务函数
        _scheduler_engine = APSchedulerEngine.get_instance()
        register_builtin_tasks(_scheduler_engine)

        # 注册旧版调度任务（爬虫、健康检查）到 APScheduler
        _register_legacy_tasks(_scheduler_engine)

        # 启动调度器
        _scheduler_engine.start()
        logger.info("[OK] APScheduler 调度器已启动（角色=%s）", _process_role)

        # 存入 app.state 供其他模块使用
        app.state.scheduler_engine = _scheduler_engine
    else:
        logger.warning(
            "[ProcessRole] 角色=%s：本进程不启动调度器（由独立调度进程承担）——若没有调度进程在跑，定时任务将不会执行！",
            _process_role,
        )
        app.state.scheduler_engine = None

    # ── 后台任务队列（shared.core.tasks，已退役）───────────────────────────────
    # C2 后续：tasks 通道已弃用（DeprecationWarning 已挂），job 执行统一走
    # shared.core.jobs 的持久化消费循环（上面的 start_background_consumer），
    # 此处不再启动 tasks worker，避免双通道并存。

    # ── ADR-025 后端事件总线：订阅注册 + 启动期自检 ──────────────────────
    try:
        from backend.src.apps.crawler.events import (
            assert_required_subscriptions,
            register_crawler_event_subscriptions,
        )

        register_crawler_event_subscriptions()
        # 启动期自检：关键事件无 handler 则记录错误；EVENTBUS_STRICT=1 时升级为
        # 启动中止（试点默认非严格，保证可回退）。
        try:
            assert_required_subscriptions()
        except RuntimeError as _sub_err:
            if settings.EVENTBUS_STRICT:
                raise
            logger.error("事件总线启动期自检未通过（pilot 继续启动）: %s", _sub_err)
        else:
            logger.info("[OK] 后端事件总线订阅已注册并通过启动期自检")
    except Exception as _exc:
        logger.error("事件总线订阅注册失败: %s", _exc)
        if settings.EVENTBUS_STRICT:
            raise

    # ── SQLite 全局插桩（C02b）：让锁等待在**全仓**可见 ─────────────────
    # connection_factory 只覆盖 15% 的连接；其余 304 处裸 sqlite3.connect
    # 此前完全无指标。没有锁等待指标就无法归因随机 500（见 ADR-041 / ADR-035）。
    # 只做观测，不改 PRAGMA（统一 PRAGMA 是 D02 的独立任务，需单独验证）。
    try:
        from backend.src.shared.core.sqlite_instrumentation import install as _install_sqlite_probe

        _install_sqlite_probe()
    except Exception as _exc:  # pragma: no cover - 插桩失败不得阻断启动
        logger.warning("SQLite 全局插桩未启用: %s", _exc)

    # ── D02 统一 baseline PRAGMA（ADR-035）：让全仓所有裸 sqlite3.connect 连接也拿到
    # busy_timeout / foreign_keys / cache_size，scheduler.db 强制 WAL。
    # ⚠️ **必须装在 C02b 之后**：本模块包裹（非替换）C02b 的插桩 connect；
    # 若装在 C02b 之前，C02b 后装会覆写 sqlite3.connect、把本模块挤出链路。
    # 不动 synchronous、保留其它库 journal_mode。逃生口 SQLITE_PRAGMA=0（与
    # SQLITE_INSTRUMENTATION=0 正交）。
    try:
        from backend.src.shared.core.sqlite_pragmas import install as _install_sqlite_pragma

        _install_sqlite_pragma()
    except Exception as _exc:  # pragma: no cover - 注入失败不得阻断启动
        logger.warning("统一 baseline PRAGMA 未启用: %s", _exc)

    # ── ADR-041 启动期断言：三强制指标必须已注册 ─────────────────────────
    # 锁等待 / 慢 SQL / 写事务耗时是"能不能排查线上问题"的前提（架构蓝图链条 A：
    # 锁不可观测 → 随机 500 无法归因 → 只能重启）。若它们因重构被漏掉，
    # 表现是"指标为空"而不是报错，所以必须在启动期显式检查。
    # 缺失时：默认记 ERROR 但继续启动（不阻断）；STRICT_BOOT=1 时中止。
    try:
        from backend.src.shared.core.metrics import assert_metrics_registered

        _missing_metrics = assert_metrics_registered()
        if _missing_metrics:
            _msg = "缺少 ADR-041 强制指标: " + ", ".join(_missing_metrics)
            if settings.STRICT_BOOT:
                raise RuntimeError(_msg)
            logger.error("[Metrics] %s（prometheus 读数将缺失，排障会退回翻日志）", _msg)
    except RuntimeError:
        raise
    except Exception as _exc:  # pragma: no cover - 指标模块不可用不得阻断启动
        logger.warning("强制指标自检未能执行: %s", _exc)

    # ── JOB_BACKEND=db 时：API 进程内也起 job 消费线程（J03）─────────────────
    # 认领是原子的（BEGIN IMMEDIATE），即使 worker 进程同时在跑也**不会双执行** ——
    # 两边只是抢同一条队列。stop event 在 shutdown 段置位。
    _job_consumer_stop = None
    try:
        from backend.src.shared.core.jobs.backend import DB, get_backend
        from backend.src.shared.core.jobs.handlers_builtin import register_builtin_handlers

        if get_backend() == DB:
            register_builtin_handlers()
            from backend.src.shared.core.jobs.consumer import start_background_consumer

            _job_consumer_stop = start_background_consumer(f"api-{os.getpid()}")
            logger.info("[OK] 进程内 job 消费线程已启动（JOB_BACKEND=db）")
    except Exception as _job_exc:  # noqa: BLE001 - 消费线程起不来不得阻断启动
        logger.error("job 消费线程启动失败：%s", _job_exc)

    # ── 遗留调度线程（industry_news_crawler 等外部爬虫，已禁用自动启动）────────
    # start_legacy_schedulers()  # ← 已禁用，避免后端启动时自动拉起 Chrome 浏览器自动化
    _legacy_schedulers_started = False

    logger.info("[OK] 统一后端 API 启动完成（端口 8002）")

    yield

    # 关闭流程
    logger.info("🛑 Shutting down...")

    # job 消费线程停止（先于其他关闭步骤，避免关闭中还在认领任务）
    if _job_consumer_stop is not None:
        _job_consumer_stop.set()

    # APScheduler 关闭
    if _scheduler_engine is not None:
        _scheduler_engine.shutdown(wait=True)

    # 后台任务队列（tasks，已退役）：无需停止 —— job 消费循环由 _job_consumer_stop 处理。

    # 遗留调度线程关闭（仅当启动时成功启动了遗留调度器）
    if _legacy_schedulers_started:
        from backend.src.bootstrap.scheduler_init import stop_legacy_schedulers

        stop_legacy_schedulers()

    # 关闭数据库注册表连接池
    from backend.src.db.db_init import registry as db_registry

    db_registry.dispose_all()
    logger.warning("[OK] 已关闭")


def _register_legacy_tasks(engine: "APSchedulerEngine") -> None:
    """注册旧版调度任务到 APScheduler（作为统一调度的一部分）"""
    # 注册爬虫调度任务包装函数
    engine.register_task_func("run_crawler_scheduler", _crawler_scheduler_task)
    engine.register_task_func("run_health_check", _health_check_task)
    logger.info("已注册旧版调度任务到 APScheduler")

    # 注册 Cattle Global 每日定时采集
    from backend.src.bootstrap.scheduler_init import (
        init_cattle_global_freshness_scheduler,
        init_cattle_global_scheduler,
        init_logs_retention_scheduler,
    )

    init_cattle_global_scheduler(engine)
    # 注册 Cattle Global 每日新鲜度监控（03:00，错开 02:00 采集窗口）
    init_cattle_global_freshness_scheduler(engine)
    # 注册 logs.db 保留期清理（每周日 04:00，错开上面两个窗口；可用
    # LOGS_RETENTION_ENABLED=false 关闭）
    init_logs_retention_scheduler(engine)


async def _crawler_scheduler_task() -> str:
    """爬虫调度任务（包装旧版实现）"""
    try:
        from backend.src.apps.business_crawler.application.scheduler import crawler_scheduler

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
        from backend.src.bootstrap.gateway_manager import GatewayManager

        sessions = GatewayManager.list_sessions()
        if sessions:
            healthy = sum(1 for s in sessions if GatewayManager.build_health_info(s).get("is_healthy"))
            logger.info(f"健康检查: {healthy}/{len(sessions)} 网关在线")

        # 数据库连接检查
        from backend.src.db.registry import registry

        stats = registry.get_all_stats()
        db_stats = stats.get("databases", stats) if isinstance(stats, dict) else {}
        unhealthy = [k for k, v in db_stats.items() if not v.get("engine_ready", True)]
        if unhealthy:
            logger.warning(f"数据库异常: {unhealthy}")

        return "健康检查完成，所有服务正常"
    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        return f"健康检查失败: {e}"
