"""海运运价采集定时调度配置。

使用 APScheduler 的 AsyncIOScheduler 管理三个数据源的定时采集任务。

调度规则：
    - CICFI：每周四 09:00 (Asia/Shanghai) — 上海航运交易所每周四更新
    - XSI-C：每日 09:00 — Xeneta 每日更新
    - FBX：  每日 09:05 — Freightos 每日更新（错开 5 分钟）
    - SCFI： 每周五 15:30 — 上海出口集装箱运价指数
    - CCFI： 每周五 15:35 — 中国出口集装箱运价指数（错开5分钟避免反爬）
    - Signal Ocean：每周一 09:00
    - Compass Maritime：每周一 09:05
    - New ConTex：每周一 09:10
    - HARPEX：每周一 09:15
    - BDI：  每日 09:00 — 波罗的海干散货指数
    - BDTI： 每日 09:05 — 波罗的海原油油轮指数（错开5分钟）

用法：
    在 lifespan.py 的 APScheduler 初始化流程中调用：
        from backend.src.apps.shipping.infrastructure.scheduler import setup_shipping_scheduler
        setup_shipping_scheduler(engine)
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from backend.db.async_engine import get_async_db
from backend.src.apps.shipping.application.commands import CrawlCommand
from backend.src.apps.shipping.application.handlers import CrawlCommandHandler
from backend.src.apps.shipping.domain.entities import CrawlLog
from backend.src.apps.shipping.infrastructure.repositories import SqlShippingRepository

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 调度配置
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# 任务ID前缀，用于 APScheduler 的 job_id
_JOB_ID_PREFIX = "shipping_crawl"

# 各数据源的 cron 表达式（Asia/Shanghai 时区）
_SCHEDULE_CONFIG: dict[str, dict] = {
    "CICFI": {
        "job_id": f"{_JOB_ID_PREFIX}_cicfi",
        "cron": {"day_of_week": "3", "hour": "9", "minute": "0"},  # 每周四 09:00
        "description": "CICFI 进口集装箱运价指数采集（每周四）",
    },
    "XSIC": {
        "job_id": f"{_JOB_ID_PREFIX}_xsic",
        "cron": {"hour": "9", "minute": "0"},  # 每日 09:00
        "description": "XSI-C Xeneta 运价指数采集（每日）",
    },
    "FBX": {
        "job_id": f"{_JOB_ID_PREFIX}_fbx",
        "cron": {"hour": "9", "minute": "5"},  # 每日 09:05（错开5分钟）
        "description": "FBX 波罗的海货运指数采集（每日，错开5分钟）",
    },
    "SCFI": {
        "job_id": f"{_JOB_ID_PREFIX}_scfi",
        "cron": {"day_of_week": "4", "hour": "15", "minute": "30"},  # 每周五 15:30
        "description": "SCFI 上海出口集装箱运价指数采集（每周五 15:30）",
    },
    "CCFI": {
        "job_id": f"{_JOB_ID_PREFIX}_ccfi",
        "cron": {"day_of_week": "4", "hour": "15", "minute": "35"},  # 每周五 15:35（错开5分钟避免反爬）
        "description": "CCFI 中国出口集装箱运价指数采集（每周五 15:35）",
    },
    "SIGNAL_OCEAN": {
        "job_id": f"{_JOB_ID_PREFIX}_signal_ocean",
        "cron": {"day_of_week": "0", "hour": "9", "minute": "0"},  # 每周一 09:00
        "description": "Signal Ocean 运价平台采集（每周一 09:00）",
    },
    "COMPASS_MARITIME": {
        "job_id": f"{_JOB_ID_PREFIX}_compass_maritime",
        "cron": {"day_of_week": "0", "hour": "9", "minute": "5"},  # 每周一 09:05
        "description": "Compass Maritime 运价平台采集（每周一 09:05）",
    },
    "NEW_CONTEX": {
        "job_id": f"{_JOB_ID_PREFIX}_new_contex",
        "cron": {"day_of_week": "0", "hour": "9", "minute": "10"},  # 每周一 09:10
        "description": "New ConTex 集装箱运价指数采集（每周一 09:10）",
    },
    "HARPEX": {
        "job_id": f"{_JOB_ID_PREFIX}_harpex",
        "cron": {"day_of_week": "0", "hour": "9", "minute": "15"},  # 每周一 09:15
        "description": "HARPEX 哈珀·彼得森租船费率指数采集（每周一 09:15）",
    },
    "BDI": {
        "job_id": f"{_JOB_ID_PREFIX}_bdi",
        "cron": {"hour": "9", "minute": "0"},  # 每日 09:00
        "description": "BDI 波罗的海干散货指数采集（每日 09:00）",
    },
    "BDTI": {
        "job_id": f"{_JOB_ID_PREFIX}_bdti",
        "cron": {"hour": "9", "minute": "5"},  # 每日 09:05
        "description": "BDTI 波罗的海原油油轮指数采集（每日 09:05）",
    },
}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 调度任务函数
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _crawl_task(source: str) -> str:
    """执行单个数据源的采集任务。

    该函数被 APScheduler 直接调用，内部完成：
    1. 获取独立数据库会话
    2. 构建仓储和处理器
    3. 执行采集
    4. 自动提交事务

    Args:
        source: 数据来源标识（CICFI / XSIC / FBX）

    Returns:
        采集结果摘要字符串
    """
    logger.info("[Shipping Scheduler] 开始采集任务: source=%s", source)

    try:
        # 获取 shipping_freight 独立数据库的异步会话
        async for session in get_async_db("shipping_freight"):
            try:
                repo = SqlShippingRepository(session)
                handler = CrawlCommandHandler(repo)
                command = CrawlCommand(source=source, triggered_by="scheduler")
                result = await handler.handle(command)

                await session.commit()

                summary = (
                    f"[{source}] 采集完成: status={result['status']}, "
                    f"records={result['records_count']}"
                )
                logger.info("[Shipping Scheduler] %s", summary)
                return summary

            except Exception as exc:
                await session.rollback()

                # 记录失败日志（使用独立会话）
                try:
                    log = CrawlLog(
                        source=source,
                        status="FAILED",
                        records_count=0,
                        error_message=str(exc)[:500],
                        crawled_at=datetime.now(timezone.utc),
                    )
                    await repo.save_crawl_log(log)
                    await session.commit()
                except Exception as log_exc:
                    logger.error(
                        "[Shipping Scheduler] 无法写入失败日志: %s", log_exc
                    )

                error_msg = f"[{source}] 采集失败: {exc}"
                logger.error("[Shipping Scheduler] %s", error_msg)
                return error_msg

    except Exception as outer_exc:
        error_msg = f"[{source}] 数据库会话获取失败: {outer_exc}"
        logger.error("[Shipping Scheduler] %s", error_msg)
        return error_msg


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 对外接口
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def setup_shipping_scheduler(scheduler: AsyncIOScheduler) -> None:
    """向 APScheduler 注册海运运价采集定时任务。

    为 CICFI、XSIC、FBX、SCFI、CCFI、SIGNAL_OCEAN、COMPASS_MARITIME、
    NEW_CONTEX、HARPEX、BDI、BDTI 共 11 个数据源分别添加 cron 定时任务。
    异常捕获确保单个任务注册失败不会影响调度器整体运行。

    Args:
        scheduler: APScheduler 的 AsyncIOScheduler 实例
    """
    logger.info("[Shipping Scheduler] 开始注册海运运价采集定时任务...")

    for source, config in _SCHEDULE_CONFIG.items():
        try:
            scheduler.add_job(
                _crawl_task,
                trigger=CronTrigger(
                    timezone="Asia/Shanghai",
                    **config["cron"],
                ),
                id=config["job_id"],
                name=config["description"],
                args=[source],
                replace_existing=True,
                coalesce=True,  # 合并错过的执行
                max_instances=1,  # 同一任务最多同时运行1个实例
                misfire_grace_time=600,  # 10分钟容忍
            )
            logger.info(
                "[Shipping Scheduler] ✓ 已注册: %s (job_id=%s)",
                config["description"],
                config["job_id"],
            )
        except Exception as exc:
            logger.error(
                "[Shipping Scheduler] ✗ 注册失败: %s - %s",
                config["description"],
                exc,
            )

    logger.info("[Shipping Scheduler] 海运运价采集定时任务注册完成")


def remove_shipping_scheduler(scheduler: AsyncIOScheduler) -> None:
    """从 APScheduler 移除所有海运运价采集定时任务。

    Args:
        scheduler: APScheduler 的 AsyncIOScheduler 实例
    """
    for config in _SCHEDULE_CONFIG.values():
        try:
            scheduler.remove_job(config["job_id"])
            logger.info(
                "[Shipping Scheduler] 已移除任务: %s", config["job_id"]
            )
        except Exception as exc:
            logger.debug(
                "[Shipping Scheduler] 移除任务 %s 时出错（可忽略）: %s",
                config["job_id"],
                exc,
            )
