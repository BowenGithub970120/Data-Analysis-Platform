"""
输华肉类产品名单监控路由
从 monitor.py 独立迁出，spider_name 固定为 meat_import_list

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

router = APIRouter(prefix="/api/v1/meat-import", tags=["beef-meat-import"], dependencies=[Depends(get_current_user)])

_SPIDER_NAME = "meat_import_list"
_SPIDER_KEY = "meat"


# ── 爬虫后台运行管理 ────────────────────────────────────────

_running_proc: subprocess.Popen | None = None
_proc_lock = threading.Lock()


def _run_spider_bg():
    import json

    from backend.src.apps.beef_crawler.db_modules.monitor_db import update_monitor_progress as _upd
    from backend.src.apps.beef_crawler.scrapy_spiders.runner import _PROJECT_ROOT, _SINGLE_SPIDER_SCRIPT
    from backend.src.apps.beef_crawler.spider_registry import SPIDER_CLASS_PATHS

    global _running_proc

    try:
        _upd(_SPIDER_KEY, running=True, progress=0, current_page=0, total_pages=0)
    except Exception as e:
        logger.error(f"[MeatImport] 进度初始化失败: {e}")

    logger.info(f"[MeatImport] ===== {_SPIDER_NAME} 任务开始 =====")
    script_file = None
    proc = None

    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", encoding="utf-8", delete=False) as f:
            f.write(_SINGLE_SPIDER_SCRIPT)
            script_file = f.name

        proc = subprocess.Popen(
            [sys.executable, script_file, _PROJECT_ROOT, _SPIDER_NAME, json.dumps(SPIDER_CLASS_PATHS)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=_PROJECT_ROOT,
            stdin=subprocess.DEVNULL,
        )

        with _proc_lock:
            _running_proc = proc

        try:
            stdout_bytes, stderr_bytes = proc.communicate(timeout=600)
        except subprocess.TimeoutExpired:
            proc.kill()
            stdout_bytes, stderr_bytes = proc.communicate()
            logger.error("[MeatImport] 超时（>600s）")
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
            logger.info(f"[MeatImport] 完成: {result.get('items', 0)} 条")
        else:
            err = (result or {}).get("error", "未知错误")
            logger.error(f"[MeatImport] 失败: {err}")

        _upd(_SPIDER_KEY, running=False, progress=100, current_page=0, total_pages=0)

    except Exception as e:
        logger.error(f"[MeatImport] 异常: {e}", exc_info=True)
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
        logger.warning(f"[MeatImport] 读取进度失败: {e}")
        progress = {"running": False, "progress": 0, "current_page": 0, "total_pages": 0}
    return success(data=progress)


@router.post("/crawl")
def trigger_monitor_crawl():
    with _proc_lock:
        if _running_proc is not None:
            return bad_request(message="输华肉类爬虫已在运行中")

    t = threading.Thread(target=_run_spider_bg, daemon=True)
    t.start()
    return success(message=f"已触发 {_SPIDER_NAME}，任务将在后台运行")


@router.post("/cancel")
def cancel_monitor_crawl():
    global _running_proc

    with _proc_lock:
        proc = _running_proc

    if not proc or proc.poll() is not None:
        return bad_request(message="输华肉类爬虫未在运行")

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
        logger.warning(f"[MeatImport] 取消后重置进度失败: {e}")

    return success(message="已取消输华肉类爬虫")


@router.get("/enterprises")
def get_monitor_enterprises():
    enterprises = beef_service.get_meat_enterprises()
    total = len(enterprises)

    last_update = "-"
    if enterprises:
        from contextlib import suppress

        with suppress(Exception):
            last_update = enterprises[0].get("crawl_time", "")[:10]

    return success(
        data={
            "enterprises": enterprises,
            "stats": {
                "total_enterprises": total,
                "last_update": last_update,
            },
        }
    )


@router.get("/filter-options")
def get_monitor_filter_options():
    return success(data=beef_service.get_meat_filter_options())


@router.post("/change-records/clear")
def clear_monitor_change_records():
    deleted = beef_service.clear_meat_change_records()
    return success(data={"deleted": deleted, "source": "输华肉类产品名单"})


@router.get("/schedule/config")
def get_monitor_schedule_config():
    return success(data=beef_service.get_meat_schedule_config())


@router.post("/schedule/config")
async def save_monitor_schedule_config(request: Request):
    try:
        body = await request.json() or {}
    except Exception as _exc:
        logger.exception("Suppressed error in meat_import")
        body = {}
    enabled = bool(body.get("enabled", True))
    interval_hours = float(body.get("interval_hours", 24))
    meat_enabled = bool(body.get("meat_enabled", True))
    meat_interval_hours = float(body.get("meat_interval_hours", 24))

    valid_intervals = [0.5, 1, 3, 6, 12, 24]
    for name, val in [
        ("interval_hours", interval_hours),
        ("meat_interval_hours", meat_interval_hours),
    ]:
        if val not in valid_intervals:
            return bad_request(message=f"{name} 必须是 {valid_intervals} 之一")

    beef_service.save_meat_schedule_config(enabled, interval_hours, meat_enabled, meat_interval_hours)
    return success(
        data={
            "enabled": enabled,
            "interval_hours": interval_hours,
            "meat_enabled": meat_enabled,
            "meat_interval_hours": meat_interval_hours,
        }
    )


@router.post("/enterprises/batch-delete")
async def batch_delete_enterprises(request: Request):
    try:
        body = await request.json() or {}
    except Exception as _exc:
        logger.exception("Suppressed error in meat_import")
        body = {}
    ids = body.get("ids", [])
    if not ids or not isinstance(ids, list):
        return bad_request(message="请传入有效的 ids 列表")
    deleted = beef_service.batch_delete_meat_enterprises([int(i) for i in ids if str(i).isdigit()])
    return success(data={"deleted": deleted})
