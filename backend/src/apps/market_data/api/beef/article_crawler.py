"""
文章爬虫控制路由
合并自 system_router (crawl/schedule) + crawl.py (DDD桥接/进度/日志)

[OK] 爬虫控制：触发 17 个文章 spider + 停止 + 状态
[OK] 调度配置：文章爬虫定时任务配置
[OK] DDD 桥接：手动触发价格爬虫 (roujiaosuo/beeftochina/mooket)
[OK] 运行监控：进度 + 日志

重构：所有 SQLite 操作委托给 BeefService
重构：CrawlerProcessService 调用委托给 BeefService Facade，Router 不再直接访问 DDD 内部层
"""

# legacy: permanent — 永久保留，不迁移 DDD（ADR-005/028）

import json
import logging
from datetime import datetime as _dt

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel

from backend.src.apps.market_data.infrastructure.beef_service import beef_service
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.responses import bad_request, success

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/article-crawler", tags=["beef-article-crawler"], dependencies=[Depends(get_current_user)]
)


# ══════════════════════════════════════════════════════════════
#  1. 调度配置 (来自 system_router)
# ══════════════════════════════════════════════════════════════


@router.get("/schedule/config")
def get_scheduler_config():
    """获取文章爬虫定时配置"""
    from beef_crawler import database as db

    return success(data=db.get_scheduler_config())


@router.post("/schedule/config")
async def save_scheduler_config(request: Request):
    """保存文章爬虫定时配置"""
    from beef_crawler import database as db

    from backend.src.apps.beef_crawler.schedulers import article_scheduler as sched

    try:
        body = await request.json() or {}
    except Exception as _exc:
        logger.exception("Suppressed error in article_crawler")
        body = {}
    enabled = bool(body.get("enabled", True))
    interval_hours = int(body.get("interval_hours", 6))
    global_limit = int(body.get("global_limit", 10))
    per_spider_limits = body.get("per_spider_limits", {})
    show_limit_settings = bool(body.get("show_limit_settings", False))
    show_spider_schedules = bool(body.get("show_spider_schedules", False))
    proxy_enabled = bool(body.get("proxy_enabled", False))
    proxy_url = str(body.get("proxy_url", "") or "").strip()
    if proxy_enabled and not proxy_url:
        return bad_request("启用代理时必须填写代理地址")
    if proxy_url and not (
        proxy_url.startswith("http://") or proxy_url.startswith("https://") or proxy_url.startswith("socks5://")
    ):
        return bad_request("代理地址必须以 http://、https:// 或 socks5:// 开头")
    if interval_hours not in (1, 3, 6, 12, 24):
        return bad_request("interval_hours 必须是 1/3/6/12/24 之一")
    if global_limit < 1 or global_limit > 100:
        return bad_request("global_limit 必须在 1-100 之间")

    db.save_scheduler_config(
        enabled,
        interval_hours,
        global_limit,
        per_spider_limits,
        show_limit_settings,
        show_spider_schedules,
        proxy_enabled,
        proxy_url,
    )
    sched.start_scheduler(enabled, interval_hours)
    return success(
        data={
            "enabled": enabled,
            "interval_hours": interval_hours,
            "global_limit": global_limit,
            "per_spider_limits": per_spider_limits,
            "show_limit_settings": show_limit_settings,
            "show_spider_schedules": show_spider_schedules,
            "proxy_enabled": proxy_enabled,
            "proxy_url": proxy_url,
        },
    )


# ══════════════════════════════════════════════════════════════
#  2. 爬虫定时列表 (来自 system_router)
# ══════════════════════════════════════════════════════════════


@router.get("/schedule/spiders")
def get_spider_schedules():
    """获取文章爬虫的定时配置（不含海关监听爬虫）"""
    from beef_crawler import database as db

    from backend.src.apps.beef_crawler.spider_registry import ARTICLE_SPIDER_NAMES

    schedules = db.get_spider_schedules()
    article_set = set(ARTICLE_SPIDER_NAMES)
    schedules = [s for s in schedules if s.get("spider_name") in article_set]
    return success(data=schedules)


@router.post("/schedule/spiders/init")
async def init_spider_schedules(request: Request):
    """初始化所有文章爬虫的默认配置"""
    from beef_crawler import database as db

    try:
        body = await request.json() or {}
    except Exception as _exc:
        logger.exception("Suppressed error in article_crawler")
        body = {}
    default_interval = body.get("default_interval_hours", 6)
    db.init_spider_schedules(default_interval)
    return success(data={"msg": "爬虫定时配置已初始化", "default_interval_hours": default_interval})


@router.post("/schedule/spiders/{spider_name}")
async def update_spider_schedule(spider_name: str, request: Request):
    """更新单个文章爬虫的定时配置"""
    from beef_crawler import database as db

    from backend.src.apps.beef_crawler.spider_registry import ARTICLE_SPIDER_NAMES

    if spider_name not in ARTICLE_SPIDER_NAMES:
        return bad_request("该接口仅支持文章爬虫，海关监听请使用独立监听配置")

    try:
        body = await request.json() or {}
    except Exception as _exc:
        logger.exception("Suppressed error in article_crawler")
        body = {}
    enabled = body.get("enabled", True)
    interval_hours = body.get("interval_hours", 6)
    if interval_hours not in (1, 3, 6, 12, 24):
        return bad_request("interval_hours 必须是 1/3/6/12/24 之一")

    db.update_spider_schedule(spider_name, enabled, interval_hours)
    return success(data={"spider_name": spider_name, "enabled": enabled, "interval_hours": interval_hours})


# ══════════════════════════════════════════════════════════════
#  3. 文章爬虫控制 (来自 system_router)
# ══════════════════════════════════════════════════════════════


@router.post("/crawl")
async def trigger_article_crawl(request: Request = None):
    """手动触发资讯爬虫 — 启动全部文章 spider（USDA/MLA/微信...）

    可选参数（JSON body）:
        start_date: 开始日期 (YYYY-MM-DD)
        end_date: 结束日期 (YYYY-MM-DD)
    """
    from backend.src.apps.beef_crawler.schedulers import article_scheduler as sched

    body = {}
    if request:
        try:
            body = await request.json()
        except Exception:
            body = {}
    start_date = str(body.get("start_date", "")).strip()
    end_date = str(body.get("end_date", "")).strip()

    result = sched.trigger_manual(start_date=start_date, end_date=end_date)
    if result.get("triggered"):
        return success(data=result)
    else:
        return bad_request(result.get("msg", ""))


@router.post("/stop")
def stop_article_crawl():
    """停止资讯爬虫 — 仅停止文章 spider，不影响价格爬虫"""
    from backend.src.apps.beef_crawler.schedulers import article_scheduler as sched

    result = sched.stop_crawl()
    if result.get("stopped"):
        return success(data=result)
    else:
        return bad_request(result.get("msg", ""))


@router.get("/status")
def get_article_crawl_status():
    """获取文章爬虫运行状态"""
    from backend.src.apps.beef_crawler.schedulers import article_scheduler as sched

    status = sched.get_status()
    return success(data=status)


# ══════════════════════════════════════════════════════════════
#  4. DDD 桥接 — 手动触发价格爬虫 (来自 crawl.py)
# ══════════════════════════════════════════════════════════════


class ManualCrawlRequest(BaseModel):
    """手动爬取请求参数"""

    catid: list[int] | None = None
    start_date: str | None = None
    end_date: str | None = None
    product_category: str | None = None
    keyword: str | None = None
    limit: int | None = None
    page_size: int | None = None


@router.post("/ddd/manual")
async def manual_crawl(body: ManualCrawlRequest = ManualCrawlRequest()):
    """手动触发价格爬虫 — 桥接到 DDD crawler 模块"""
    crawler_params = {
        "roujiaosuo": {"catid": body.catid} if body.catid else {},
        "beeftochina": {
            k: v for k, v in {"start_date": body.start_date, "end_date": body.end_date}.items() if v is not None
        },
        "mooket": {"product_category": body.product_category} if body.product_category else {},
    }

    results = []
    for name in ["roujiaosuo", "beeftochina", "mooket"]:
        try:
            ok, msg = beef_service.start_crawler(name, **crawler_params[name])
            results.append({"name": name, "started": ok, "msg": msg})
        except Exception as e:
            logger.warning(f"启动 {name} 爬虫失败: {e}")
            results.append({"name": name, "started": False, "msg": str(e)})

    started_any = any(r["started"] for r in results)
    already_running = all(not r["started"] for r in results)

    now_iso = _dt.now().isoformat()
    beef_service.insert_crawl_progress(
        running=started_any,
        current_spider="DDD crawler 模块" if started_any else "",
        total_spiders=len(results),
        completed_spiders=sum(1 for r in results if not r["started"]),
        spider_progress="{}",
        start_time=now_iso if started_any else "",
        updated_at=now_iso,
    )

    beef_service.insert_crawl_log(
        started_at=now_iso,
        status="running" if started_any else "idle",
        total_new=0,
        detail="通过 DDD crawler 模块触发："
        + "; ".join(f"{r['name']}: {'已启动' if r['started'] else r['msg']}" for r in results),
    )

    return success(
        data={"triggered": started_any, "results": results},
        message=(
            "已通过 DDD crawler 模块触发价格爬虫"
            if started_any
            else "所有价格爬虫已在运行中"
            if already_running
            else "爬虫启动失败"
        ),
    )


@router.post("/ddd/stop")
async def stop_price_crawl():
    """停止价格爬虫 — 桥接到 DDD crawler 模块"""
    results = []
    for name in ["roujiaosuo", "beeftochina", "mooket"]:
        try:
            beef_service.stop_crawler(name)
            results.append({"name": name, "stopped": True})
        except Exception as e:
            logger.warning(f"停止 {name} 爬虫失败: {e}")
            results.append({"name": name, "stopped": False, "error": str(e)})

    now_iso = _dt.now().isoformat()
    beef_service.update_crawl_progress_stopped(updated_at=now_iso)

    beef_service.insert_crawl_log(
        started_at=now_iso,
        status="stopped",
        detail="已通过 DDD crawler 模块停止",
        ended_at=now_iso,
    )

    return success(data={"results": results}, message="已通过 DDD crawler 模块发送停止信号")


# ══════════════════════════════════════════════════════════════
#  5. 运行监控 — 进度 + 日志 (来自 crawl.py)
# ══════════════════════════════════════════════════════════════


@router.get("/progress")
def get_crawl_progress():
    """获取爬取进度详情"""
    row = beef_service.get_crawl_progress()
    if not row:
        return success(
            data={
                "running": False,
                "total_spiders": 0,
                "completed_spiders": 0,
                "progress_percent": 0,
                "current_spider": "",
                "spider_progress": {},
            },
        )

    spider_progress_raw = row.get("spider_progress", "{}")
    try:
        spider_progress = json.loads(spider_progress_raw) if spider_progress_raw else {}
    except Exception as _exc:
        logger.exception("Suppressed error in article_crawler")
        spider_progress = {}

    return success(
        data={
            "running": bool(row.get("running", 0)),
            "total_spiders": row.get("total_spiders", 0),
            "completed_spiders": row.get("completed_spiders", 0),
            "progress_percent": row.get("progress_percent", 0),
            "current_spider": row.get("current_spider", ""),
            "spider_progress": spider_progress,
        },
    )


@router.get("/logs")
def crawl_logs(limit: int = Query(10, ge=1, le=500)):
    """获取爬取日志"""
    logs = beef_service.get_crawl_logs(limit=limit)
    return success(data=logs)
