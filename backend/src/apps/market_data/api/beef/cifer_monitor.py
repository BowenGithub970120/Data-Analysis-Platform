"""
海关总署 CIFER 监控路由
从 monitor.py 独立迁出，spider_name 固定为 cifer_query

重构：所有 SQLite 操作委托给 BeefService
"""

# legacy: permanent — 永久保留，不迁移 DDD（ADR-005/028）

import logging
import os
import subprocess
import sys
import tempfile
import threading

from fastapi import APIRouter, Depends, Request

from backend.src.apps.market_data.infrastructure.beef_service import beef_service
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.responses import bad_request, success

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cifer-monitor", tags=["beef-cifer-monitor"], dependencies=[Depends(get_current_user)]
)

_SPIDER_NAME = "cifer_query"
_SPIDER_KEY = "cifer"


# ── 爬虫后台运行管理 ────────────────────────────────────────

_running_proc: subprocess.Popen | None = None
_proc_lock = threading.Lock()

# 模块加载时清理残留的 running 状态（后端重启后旧进程已死，但 DB 里 running 仍为 1）
try:
    from backend.src.apps.beef_crawler.db_modules.monitor_db import reset_monitor_progress

    reset_monitor_progress("cifer")
    logger.info("已清理 cifer_monitor 路由模块的残留 running 状态")
except Exception as _e:
    logger.debug(f"清理 cifer running 状态跳过: {_e}")


def _run_spider_bg():
    import json

    from backend.src.apps.beef_crawler.db_modules.monitor_db import update_monitor_progress as _upd
    from backend.src.apps.beef_crawler.scrapy_spiders.runner import _PROJECT_ROOT, _SINGLE_SPIDER_SCRIPT
    from backend.src.apps.beef_crawler.spider_registry import SPIDER_CLASS_PATHS

    global _running_proc

    # 读取 CIFER 类别配置
    cifer_categories = ["0101"]  # 默认值
    try:
        schedule_cfg = beef_service.get_cifer_schedule_config()
        cifer_categories = schedule_cfg.get("cifer_categories", ["0101"])
        if not cifer_categories:
            cifer_categories = ["0101"]
    except Exception as e:
        logger.warning(f"[CIFER] 读取类别配置失败，使用默认值: {e}")

    # 动态超时：水产品可能上千页，按较大基准 + 缓冲
    # 牛肉/猪肉/羊肉约 100-200 页，水产品可能 500-2000 页
    # 每类别按 3600s（1小时）基础，4 类别全跑约 4.5 小时
    timeout_per_cat = 3600
    timeout_buffer = 600
    dynamic_timeout = len(cifer_categories) * timeout_per_cat + timeout_buffer
    logger.info(f"[CIFER] 类别数={len(cifer_categories)}, 动态超时={dynamic_timeout}s")

    try:
        _upd(_SPIDER_KEY, running=True, progress=0, current_page=0, total_pages=0)
    except Exception as e:
        logger.error(f"[CIFER] 进度初始化失败: {e}")

    logger.info(f"[CIFER] ===== {_SPIDER_NAME} 任务开始 ===== categories={cifer_categories}")
    script_file = None
    proc = None

    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", encoding="utf-8", delete=False) as f:
            f.write(_SINGLE_SPIDER_SCRIPT)
            script_file = f.name

        proc = subprocess.Popen(
            [
                sys.executable,
                script_file,
                _PROJECT_ROOT,
                _SPIDER_NAME,
                json.dumps(SPIDER_CLASS_PATHS),
                json.dumps(cifer_categories),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=_PROJECT_ROOT,
            stdin=subprocess.DEVNULL,
        )

        with _proc_lock:
            _running_proc = proc

        try:
            stdout_bytes, stderr_bytes = proc.communicate(timeout=dynamic_timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            stdout_bytes, stderr_bytes = proc.communicate()
            logger.error(f"[CIFER] 超时（>{dynamic_timeout}s），类别={cifer_categories}")
        finally:
            with _proc_lock:
                _running_proc = None

        stdout_text = stdout_bytes.decode("utf-8", errors="replace")
        result = None
        for line in reversed(stdout_text.splitlines()):
            stripped = line.strip()
            if stripped.startswith("{"):
                try:
                    result = json.loads(stripped)
                    break
                except json.JSONDecodeError:
                    pass

        if result and result.get("status") == "ok":
            items = result.get("items", 0)
            categories_ok = result.get("categories_ok", [])
            categories_fail = result.get("categories_fail", [])
            logger.info(f"[CIFER] 完成: {items} 条, 成功类别={categories_ok}, 失败类别={categories_fail}")
        else:
            err = (result or {}).get("error", "未知错误")
            logger.error(f"[CIFER] 失败: {err}")

        _upd(_SPIDER_KEY, running=False, progress=100, current_page=0, total_pages=0)

    except Exception as e:
        logger.error(f"[CIFER] 异常: {e}", exc_info=True)
        from contextlib import suppress

        with suppress(Exception):
            _upd(_SPIDER_KEY, running=False, progress=0, current_page=0, total_pages=0)
    finally:
        if script_file and os.path.exists(script_file):
            from contextlib import suppress

            with suppress(OSError):
                os.unlink(script_file)


# ── 路由 ────────────────────────────────────────────────────


@router.get("/status")
def get_monitor_status():
    try:
        from backend.src.apps.beef_crawler.db_modules.monitor_db import get_monitor_progress as _get_progress

        result = _get_progress()
        progress = result.get(_SPIDER_KEY, {"running": False, "progress": 0, "current_page": 0, "total_pages": 0})
    except Exception as e:
        logger.warning(f"[CIFER] 读取进度失败: {e}")
        progress = {"running": False, "progress": 0, "current_page": 0, "total_pages": 0}
    return success(data=progress)


@router.post("/crawl")
def trigger_monitor_crawl():
    with _proc_lock:
        if _running_proc is not None:
            return bad_request("CIFER 爬虫已在运行中")

    t = threading.Thread(target=_run_spider_bg, daemon=True)
    t.start()
    return success(message=f"已触发 {_SPIDER_NAME}，任务将在后台运行")


@router.post("/cancel")
def cancel_monitor_crawl():
    global _running_proc

    with _proc_lock:
        proc = _running_proc

    if not proc or proc.poll() is not None:
        return bad_request("CIFER 爬虫未在运行")

    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()

    try:
        from backend.src.apps.beef_crawler.db_modules.monitor_db import update_monitor_progress as _upd

        _upd(_SPIDER_KEY, running=False, progress=0, current_page=0, total_pages=0)
    except Exception as e:
        logger.warning(f"[CIFER] 取消后重置进度失败: {e}")

    return success(message="已取消 CIFER 爬虫")


@router.get("/enterprises")
def get_monitor_enterprises():
    enterprises = beef_service.get_cifer_enterprises()
    total = len(enterprises)

    last_update = "-"
    if enterprises:
        from contextlib import suppress

        with suppress(Exception):
            last_update = enterprises[0].get("crawl_time", "")[:10]

    status_map = {}
    for e in enterprises:
        st = e.get("status") or "未知"
        status_map[st] = status_map.get(st, 0) + 1
    status_distribution = [{"status": k, "count": v} for k, v in status_map.items()]
    status_distribution.sort(key=lambda x: x["count"], reverse=True)

    return success(
        data={
            "enterprises": enterprises,
            "stats": {
                "total_enterprises": total,
                "last_update": last_update,
            },
            "status_distribution": status_distribution,
        },
    )


@router.get("/filter-options")
def get_monitor_filter_options():
    return success(data=beef_service.get_cifer_filter_options())


@router.post("/change-records/clear")
def clear_monitor_change_records():
    deleted = beef_service.clear_cifer_change_records()
    return success(data={"deleted": deleted, "source": "海关总署CIFER查询"})


@router.get("/schedule/config")
def get_monitor_schedule_config():
    return success(data=beef_service.get_cifer_schedule_config())


@router.post("/schedule/config")
async def save_monitor_schedule_config(request: Request):
    try:
        body = await request.json() or {}
    except Exception as _exc:
        logger.exception("Suppressed error in cifer_monitor")
        body = {}
    enabled = bool(body.get("enabled", True))
    interval_hours = float(body.get("interval_hours", 24))
    cifer_enabled = bool(body.get("cifer_enabled", True))
    cifer_interval_hours = float(body.get("cifer_interval_hours", 24))
    cifer_categories = body.get("cifer_categories", ["0101"])
    # 验证类别值
    valid_codes = {"0101", "0102", "0103", "18"}
    if isinstance(cifer_categories, list):
        cifer_categories = [c for c in cifer_categories if c in valid_codes]
    else:
        cifer_categories = ["0101"]
    if not cifer_categories:
        cifer_categories = ["0101"]

    valid_intervals = [0.5, 1, 3, 6, 12, 24]
    for name, val in [
        ("interval_hours", interval_hours),
        ("cifer_interval_hours", cifer_interval_hours),
    ]:
        if val not in valid_intervals:
            return bad_request(f"{name} 必须是 {valid_intervals} 之一")

    beef_service.save_cifer_schedule_config(
        enabled, interval_hours, cifer_enabled, cifer_interval_hours, cifer_categories
    )
    return success(
        data={
            "enabled": enabled,
            "interval_hours": interval_hours,
            "cifer_enabled": cifer_enabled,
            "cifer_interval_hours": cifer_interval_hours,
            "cifer_categories": cifer_categories,
        },
    )


@router.post("/enterprises/batch-delete")
async def batch_delete_enterprises(request: Request):
    try:
        body = await request.json() or {}
    except Exception as _exc:
        logger.exception("Suppressed error in cifer_monitor")
        body = {}
    ids = body.get("ids", [])
    if not ids or not isinstance(ids, list):
        return bad_request("请传入有效的 ids 列表")
    deleted = beef_service.batch_delete_cifer_enterprises([int(i) for i in ids if str(i).isdigit()])
    return success(data={"deleted": deleted})
