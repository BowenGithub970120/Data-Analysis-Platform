import logging

logger = logging.getLogger(__name__)

"""
文章爬虫调度器

支持手动触发和定时调度，底层通过 Scrapy 子进程执行爬取。
"""

import json
import logging
import os
import signal
import subprocess
import threading
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

logger = logging.getLogger(__name__)

import contextlib  # noqa: E402

import backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules as _db_mod  # noqa: E402
from backend.src.apps.industry_news_crawler.application.spider_registry import (  # noqa: E402
    ARTICLE_SPIDER_NAMES,
    SPIDER_CLASS_PATHS,
)
from backend.src.apps.industry_news_crawler.domain._beef_utils import (
    get_python_executable as _get_python_executable,  # noqa: E402
)

# ── 全局状态 ──────────────────────────────────────────────────────────

_scheduler = BackgroundScheduler(timezone="Asia/Shanghai")

_crawl_status = {
    "state": "idle",  # idle | starting | running | error
    "running": False,
    "last_run": None,
    "last_result": None,
    "start_error": None,
}
_status_lock = threading.Lock()
_stop_requested = threading.Event()
_last_trigger_time = 0.0  # 上次触发时间（Unix 时间戳），用于 30 秒限流

# 当前运行的子进程引用（用于 stop_crawl 时强制终止）
_current_proc: subprocess.Popen | None = None
_current_proc_name: str | None = None
_proc_lock = threading.Lock()

# 项目根目录（schedulers/ → backend/ → 项目根）
from backend.src.shared.core.paths import BACKEND_DIR

_PROJECT_ROOT = str(BACKEND_DIR)  # backend/
# 项目根目录 Data-analysis/（用于子进程 PYTHONPATH，使 from backend 可解析）
_PROJECT_PARENT = os.path.dirname(_PROJECT_ROOT)

# ── WebSocket 广播（静默降级）─────────────────────────────────────────

try:
    from backend.src.apps.industry_news_crawler.infrastructure.messaging.websocket_service import (
        broadcast_crawl_status as _ws_broadcast,
    )
except Exception as _exc:
    _ws_broadcast = None  # noqa: BLE001 optional dependency


def _broadcast_status():
    if _ws_broadcast is not None:
        try:
            _ws_broadcast(
                {
                    "running": _crawl_status["running"],
                    "last_run": _crawl_status["last_run"],
                    "last_result": _crawl_status["last_result"],
                    "state": _crawl_status["state"],
                }
            )
        except Exception as e:
            logger.debug(f"[ArticleScheduler] WebSocket 广播失败（已降级）: {e}")


# 稳定化：爬虫超时配置（秒）
_DEFAULT_SPIDER_TIMEOUT = 120
_PER_SPIDER_TIMEOUTS = {
    # wechat_mp token 过期时会白跑满整个超时预算（2026-12-24 取证：crawl_logs 连续 8 条被其独占超时），
    # 收紧到 60s，避免其吃掉其他 39 个 spider 的执行时间窗口。
    "wechat_mp": 60,
    "yuhu_baiying": 120,
    "la_nacion": 120,
    "globo_rural": 120,
    "drovers": 120,
    "mla_au": 120,
    "pfsc_analysis_report": 240,
    "rss_beef": 180,
    "scot_consultoria": 180,
    "usda_fas": 240,
    "moa_data": 240,
    # 2026-12-09 新增 4 个拉美站点爬虫：详情页逐篇抓取 + 2s 延迟，
    # 120s 默认预算不够，按列表规模给 180~240s
    "el_cronista": 240,
    "subrayado": 240,
    "monte_carlo": 240,
    "la_prensa": 180,
}

# 性能优先：顺序执行时先跑轻量/高收益数据源，重型站点后置
# 2026-12-24: wechat_mp 从首位移除（token 过期时会独占整个 timeout 预算，
# 让它走 _get_article_spider_run_order 的 remaining 默认顺序，排在所有优先级 spider 之后）。
_PRIORITY_SPIDER_ORDER = [
    "rss_beef",
    "mofcom_meat",
    "mofcom_trade_remedy",
    "yuhu_baiying",
    "nahs_cattle",
    "bls",
    "la_nacion",
    "infobae",
    "inac",
    "fegasacruz",
    "globo_rural",
    "drovers",
    "mla_au",
    "usda_fas",
    "scot_consultoria",
    "pfsc_analysis_report",
]


def _get_article_spider_run_order() -> list[str]:
    configured = [name for name in _PRIORITY_SPIDER_ORDER if name in ARTICLE_SPIDER_NAMES]
    remaining = [name for name in ARTICLE_SPIDER_NAMES if name not in configured]
    run_order = configured + remaining

    # wechat_mp token 过期时自动跳过（避免 60s 阻塞 + 浪费一次完整遍历预算）。
    # 取证：token 过期时 wechat_mp 返回 0 篇但 status=ok，无重试价值。
    # 通过环境变量 SKIP_WECHAT=1 显式跳过；默认仍执行，保证行为可控。
    if os.environ.get("SKIP_WECHAT", "").strip() == "1":
        run_order = [name for name in run_order if name != "wechat_mp"]
        logger.info("[ArticleScheduler] SKIP_WECHAT=1，本轮跳过 wechat_mp")

    return run_order


# ── 单 Spider 子进程脚本 ─────────────────────────────────────────────
_SINGLE_SPIDER_SCRIPT_TEMPLATE = """\
import sys, os, json, logging, traceback

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("scrapy_single_spider")

_project_root = os.getcwd()
sys.path.insert(0, _project_root)

SPIDER_NAME = {spider_name}
SPIDER_CLASS_PATH = {spider_class_path}
GLOBAL_LIMIT = {global_limit}
PER_SPIDER_LIMITS = {per_spider_limits}
SPIDER_TIMEOUT = {spider_timeout}
START_DATE = {start_date}
END_DATE = {end_date}

try:
    from scrapy.crawler import CrawlerProcess
    from scrapy.settings import Settings
    from scrapy.signals import spider_opened, spider_closed, item_scraped
    from backend.src.apps.industry_news_crawler.infrastructure.persistence.database import (
        update_crawl_progress_start_spider,
        update_crawl_progress_finish_spider,
    )

    settings = Settings()
    settings.setmodule("backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.settings", priority="project")

    parts = SPIDER_CLASS_PATH.rsplit('.', 1)
    mod = __import__(parts[0], fromlist=[parts[1]])
    cls = getattr(mod, parts[1])

    process = CrawlerProcess(settings)
    crawler = process.create_crawler(cls)
    spider_items = {{"count": 0}}
    result = {{
        "spider": SPIDER_NAME,
        "status": "error",
        "error": "unknown",
        "items": 0,
        "scraped": 0,
    }}

    def _on_spider_opened(spider):
        spider._per_spider_limits = PER_SPIDER_LIMITS
        spider._global_limit = GLOBAL_LIMIT
        spider._start_date = START_DATE
        spider._end_date = END_DATE
        update_crawl_progress_start_spider(SPIDER_NAME)
        logger.info("[SingleSpider] spider_opened: %s" % SPIDER_NAME)
        try:
            from backend.src.apps.industry_news_crawler.infrastructure.messaging.redis_bridge import publish_crawl_progress
            publish_crawl_progress({{"event": "spider_start", "spider": SPIDER_NAME}})
        except Exception as e:
            logger.debug(f"[SingleSpider] Redis 推送 spider_start 失败: {{e}}")

    def _on_item_scraped(item, response, spider):
        spider_items["count"] += 1

    def _on_spider_closed(spider, reason):
        db_new = 0
        try:
            db_new = int(spider.crawler.stats.get_value("db/new_articles", 0) or 0)
        except Exception as _exc:
            logger.exception("Suppressed error in article_scheduler")
            db_new = 0
        scraped_total = spider_items["count"]
        total_new = db_new if db_new >= 0 else scraped_total
        if reason == "finished":
            error = ""
        elif "cookie" in str(reason) or "auth" in str(reason) or "wechat" in str(reason):
            error = "微信 Cookie/Token 已失效，请重新登录微信公众平台并更新凭据"
        else:
            error = str(reason)
        update_crawl_progress_finish_spider(SPIDER_NAME, total_new, error)
        result.update({{
            "status": "ok" if reason == "finished" else "error",
            "error": error,
            "items": total_new,
            "scraped": scraped_total,
        }})
        logger.info("[SingleSpider] spider_closed: %s, reason=%s, items=%s, scraped=%s" % (SPIDER_NAME, reason, total_new, scraped_total))
        try:
            from backend.src.apps.industry_news_crawler.infrastructure.messaging.redis_bridge import publish_crawl_progress
            publish_crawl_progress({{
                "event": "spider_finish",
                "spider": SPIDER_NAME,
                "items": total_new,
                "error": error,
                "status": result["status"],
            }})
        except Exception as e:
            logger.debug(f"[SingleSpider] Redis 推送 spider_finish 失败: {{e}}")

    crawler.signals.connect(_on_spider_opened, signal=spider_opened)
    crawler.signals.connect(_on_spider_closed, signal=spider_closed)
    crawler.signals.connect(_on_item_scraped, signal=item_scraped)

    process.crawl(crawler, custom_settings={{"CLOSESPIDER_TIMEOUT": SPIDER_TIMEOUT}}, start_date=START_DATE, end_date=END_DATE)
    process.start(stop_after_crawl=True)
    logger.info(json.dumps(result, ensure_ascii=False))

except Exception as e:
    logger.error("[SingleSpider] 异常: " + str(e))
    logger.error(traceback.format_exc())
    try:
        from backend.src.apps.industry_news_crawler.infrastructure.persistence.database import update_crawl_progress_finish_spider
        update_crawl_progress_finish_spider(SPIDER_NAME, 0, str(e))
    except Exception as _exc:
        logger.exception("Suppressed error in article_scheduler")
        pass
    logger.info(json.dumps({{
        "spider": SPIDER_NAME,
        "status": "error",
        "error": str(e),
        "items": 0,
        "scraped": 0,
    }}, ensure_ascii=False))
    sys.exit(1)
"""


# ── 子进程执行 ────────────────────────────────────────────────────────


def _terminate_process_tree(proc: subprocess.Popen | None) -> None:
    if proc is None:
        return
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        else:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except Exception as _exc:
        logger.exception("Suppressed error in article_scheduler")
        with contextlib.suppress(Exception):
            proc.kill()


def _run_single_spider_subprocess(
    spider_name: str,
    *,
    global_limit: int,
    per_spider_limits: dict,
    spider_timeout: int,
    overall_timeout: int,
    start_date: str = "",
    end_date: str = "",
) -> dict:
    import tempfile
    import time as _time_module

    python_exe = _get_python_executable()
    backend_dir = _PROJECT_ROOT
    env = os.environ.copy()
    pythonpath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{_PROJECT_PARENT}{os.pathsep}{pythonpath}" if pythonpath else _PROJECT_PARENT

    cls_path = SPIDER_CLASS_PATHS.get(spider_name)
    if not cls_path:
        return {
            "spider": spider_name,
            "status": "error",
            "error": f"Spider 未注册: {spider_name}",
            "items": 0,
            "scraped": 0,
        }

    script_content = _SINGLE_SPIDER_SCRIPT_TEMPLATE.format(
        spider_name=json.dumps(spider_name, ensure_ascii=False),
        spider_class_path=json.dumps(cls_path, ensure_ascii=False),
        global_limit=global_limit,
        per_spider_limits=json.dumps(per_spider_limits, ensure_ascii=False),
        spider_timeout=spider_timeout,
        start_date=json.dumps(start_date, ensure_ascii=False),
        end_date=json.dumps(end_date, ensure_ascii=False),
    )

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False, encoding="utf-8", prefix=f"scrapy_{spider_name}_"
    ) as tmp_file:
        tmp_path = tmp_file.name
        tmp_file.write(script_content)

    proc = None
    start_time = _time_module.time()

    try:
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
        preexec_fn = os.setsid if os.name != "nt" else None
        proc = subprocess.Popen(
            [python_exe, "-X", "utf8", tmp_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=backend_dir,
            env=env,
            stdin=subprocess.DEVNULL,
            creationflags=creationflags,
            preexec_fn=preexec_fn,
        )

        global _current_proc, _current_proc_name
        with _proc_lock:
            _current_proc = proc
            _current_proc_name = spider_name

        logger.info(f"[ArticleScheduler] 启动 Spider 子进程: {spider_name}, pid={proc.pid}, timeout={overall_timeout}s")
        try:
            stdout_bytes, stderr_bytes = proc.communicate(timeout=overall_timeout)
        except subprocess.TimeoutExpired:
            _terminate_process_tree(proc)
            stdout_bytes, stderr_bytes = proc.communicate(timeout=10)
            stderr_text = stderr_bytes.decode("utf-8", errors="replace")
            logger.warning(f"[ArticleScheduler] Spider 超时并已终止: {spider_name}, timeout={overall_timeout}s")
            return {
                "spider": spider_name,
                "status": "error",
                "error": f"运行超时（>{overall_timeout}s）",
                "items": 0,
                "scraped": 0,
                "stderr": stderr_text[-3000:],
            }

        stderr_text = stderr_bytes.decode("utf-8", errors="replace")
        for line in stderr_text.splitlines():
            if line.strip():
                logger.info(f"[ScrapySubprocess:{spider_name}] {line}")

        stdout_text = stdout_bytes.decode("utf-8", errors="replace")
        result = None
        for line in reversed(stdout_text.splitlines()):
            line = line.strip()
            if line.startswith("{") and line.endswith("}"):
                try:
                    result = json.loads(line)
                    break
                except json.JSONDecodeError:
                    continue

        if result is None:
            result = {
                "spider": spider_name,
                "status": "error" if proc.returncode else "ok",
                "error": stderr_text[-1000:] or "子进程无有效输出",
                "items": 0,
                "scraped": 0,
            }

        if proc.returncode and result.get("status") != "error":
            result["status"] = "error"
            result["error"] = result.get("error") or f"退出码: {proc.returncode}"

        elapsed = int(_time_module.time() - start_time)
        logger.info(
            f"[ArticleScheduler] Spider 子进程结束: {spider_name}, code={proc.returncode}, elapsed={elapsed}s, status={result.get('status')}"
        )
        return result
    finally:
        with _proc_lock:
            if _current_proc is proc:
                _current_proc = None
                _current_proc_name = None
        with contextlib.suppress(OSError):
            os.unlink(tmp_path)


def _run_scrapy_subprocess(timeout: int = 3600, start_date: str = "", end_date: str = "") -> dict:
    import time as _time_module

    from backend.src.apps.industry_news_crawler.infrastructure.persistence import database as db

    scheduler_config = db.get_scheduler_config()
    global_limit = int(scheduler_config.get("global_limit", 30) or 30)
    raw_limits = scheduler_config.get("per_spider_limits", {}) or {}
    per_spider_limits = {k: int(v) for k, v in raw_limits.items() if v is not None}
    per_spider_timeouts = _PER_SPIDER_TIMEOUTS
    logger.info(
        f"[ArticleScheduler] 爬取条数限制 - 全局: {global_limit}, 单独: {per_spider_limits}; "
        f"超时配置 - 默认: {_DEFAULT_SPIDER_TIMEOUT}s, 单独: {per_spider_timeouts}"
    )

    try:
        db.init_crawl_progress(ARTICLE_SPIDER_NAMES)
    except Exception as e:
        logger.warning(f"[ArticleScheduler] 初始化 crawl_progress 失败，继续执行: {e}")

    spider_run_order = _get_article_spider_run_order()
    logger.info(f"[ArticleScheduler] 本轮执行顺序: {spider_run_order}")

    results = {}
    total_new = 0
    crawl_start = _time_module.time()

    for spider_name in spider_run_order:
        if _stop_requested.is_set():
            logger.info("[ArticleScheduler] 检测到停止请求，终止剩余 Spider 调度")
            return {"total_new": total_new, "detail": results, "stopped": True}

        elapsed = int(_time_module.time() - crawl_start)
        if elapsed >= timeout:
            logger.warning(f"[ArticleScheduler] 整体运行超时（>{timeout}s），停止剩余 Spider")
            return {"total_new": total_new, "detail": results, "error": f"运行超时（>{timeout}s）"}

        spider_timeout = int(per_spider_timeouts.get(spider_name, _DEFAULT_SPIDER_TIMEOUT) or _DEFAULT_SPIDER_TIMEOUT)
        remaining = max(10, timeout - elapsed)
        overall_timeout = min(max(spider_timeout, 30), remaining)

        logger.info(
            f"[ArticleScheduler] 开始执行 Spider: {spider_name}, spider_timeout={spider_timeout}s, overall_timeout={overall_timeout}s"
        )
        result = _run_single_spider_subprocess(
            spider_name,
            global_limit=global_limit,
            per_spider_limits=per_spider_limits,
            spider_timeout=spider_timeout,
            overall_timeout=overall_timeout,
            start_date=start_date,
            end_date=end_date,
        )
        results[spider_name] = result
        total_new += int(result.get("items", 0) or 0)

        if result.get("status") != "ok":
            logger.warning(f"[ArticleScheduler] Spider 执行失败: {spider_name} -> {result.get('error', '')}")
            continue

    # ── LLM 智能过滤：爬虫入库后自动触发 ──
    _MIN_NEW_ARTICLES_FOR_LLM_FILTER: int = 5
    if total_new >= _MIN_NEW_ARTICLES_FOR_LLM_FILTER:
        try:
            logger.info(
                "[ArticleScheduler] 本轮新增 %d 篇文章（>=%d），触发 LLM 智能过滤...",
                total_new,
                _MIN_NEW_ARTICLES_FOR_LLM_FILTER,
            )
            _run_llm_filter_post_crawl()
        except Exception as _llm_exc:
            logger.warning(
                "[ArticleScheduler] LLM 智能过滤失败（不影响爬虫主流程）: %s",
                _llm_exc,
            )
    else:
        logger.info(
            "[ArticleScheduler] 本轮新增 %d 篇文章（<%d），跳过 LLM 智能过滤",
            total_new,
            _MIN_NEW_ARTICLES_FOR_LLM_FILTER,
        )

    db.finish_crawl_progress()
    try:
        from backend.src.apps.industry_news_crawler.infrastructure.messaging.redis_bridge import publish_crawl_progress

        publish_crawl_progress({"event": "crawl_finish"})
    except Exception as e:
        logger.debug(f"[ArticleScheduler] Redis 推送 crawl_finish 失败: {e}")

    ok = sum(1 for r in results.values() if r.get("status") == "ok")
    logger.info(f"[ArticleScheduler] 顺序子进程执行完成：{ok}/{len(results)} 个 Spider 成功，共 {total_new} 篇文章")
    return {"total_new": total_new, "detail": results}


# ── 手动触发（HTTP API 调用）─────────────────────────────────────────


def trigger_manual(start_date: str = "", end_date: str = ""):
    """异步触发爬取，立即返回。

    Args:
        start_date: 开始日期 (YYYY-MM-DD)，空字符串表示不限制
        end_date: 结束日期 (YYYY-MM-DD)，空字符串表示不限制
    """
    global _last_trigger_time
    import time

    now = time.time()

    with _status_lock:
        if _crawl_status["running"]:
            return {"triggered": False, "msg": "爬取任务已在运行中"}

        if now - _last_trigger_time < 30.0:
            elapsed = round(30.0 - (now - _last_trigger_time), 1)
            logger.warning(f"[ArticleScheduler] 触发过于频繁，请 {elapsed}s 后再试")
            return {"triggered": False, "msg": f"触发过于频繁，请 {elapsed}s 后再试"}

        _last_trigger_time = now

    from backend.src.apps.industry_news_crawler.infrastructure.persistence import database as db_module

    db_module.reset_crawl_progress()
    db_module.init_crawl_progress(ARTICLE_SPIDER_NAMES)

    with _status_lock:
        _crawl_status["running"] = True
        _crawl_status["state"] = "starting"
        _crawl_status["start_error"] = None
        _crawl_status["last_run"] = datetime.now().isoformat()

    _broadcast_status()
    _stop_requested.clear()

    started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _run():
        from backend.src.apps.industry_news_crawler.infrastructure.persistence import database as db

        try:
            db.init_crawl_progress(ARTICLE_SPIDER_NAMES)
            result = _run_scrapy_subprocess(timeout=3600, start_date=start_date, end_date=end_date)

            ended_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            detail = result.get("detail", {})
            error = result.get("error", "")
            total_new = result.get("total_new", 0)

            if result.get("stopped"):
                db.add_crawl_log(started_at, ended_at, "stopped", total_new, detail or {"msg": "用户已停止爬取"})
                with _status_lock:
                    _crawl_status["last_result"] = {"status": "stopped", "msg": "用户已停止爬取", "detail": detail}
                    _crawl_status["state"] = "idle"
                    _crawl_status["start_error"] = None
                    _crawl_status["running"] = False
                _broadcast_status()
                logger.info("[ArticleScheduler] 爬取任务已停止")
                return

            if error and not detail:
                db.add_crawl_log(started_at, ended_at, "error", total_new, {"error": error})
                with _status_lock:
                    _crawl_status["last_result"] = {"status": "error", "error": error}
                    _crawl_status["state"] = "error"
                    _crawl_status["start_error"] = error[:200]
                    _crawl_status["running"] = False
                _broadcast_status()
                logger.error(f"[ArticleScheduler] 爬取失败: {error}")
                return

            has_failures = any(r.get("status") == "error" for r in detail.values())
            log_status = "error" if has_failures else "success"
            if error and not has_failures:
                log_status = "partial"
            db.add_crawl_log(started_at, ended_at, log_status, total_new, detail)
            ok = sum(1 for r in detail.values() if r.get("status") == "ok")
            logger.info(f"[ArticleScheduler] 爬取完成，{ok}/{len(detail)} 个 Spider 成功")
            with _status_lock:
                _crawl_status["last_run"] = ended_at
                _crawl_status["last_result"] = {
                    "status": log_status,
                    "detail": detail,
                    "started_at": started_at,
                    "ended_at": ended_at,
                    "total_new": total_new,
                    "error": error,
                }
                _crawl_status["state"] = "idle"
                _crawl_status["running"] = False
            _broadcast_status()

        except Exception as e:
            logger.exception(f"[ArticleScheduler] 爬取异常: {e}")
            with _status_lock:
                _crawl_status["state"] = "error"
                _crawl_status["start_error"] = str(e)[:200]
                _crawl_status["running"] = False
            _broadcast_status()
        finally:
            db.finish_crawl_progress()
            _db_mod._stats_cache.clear()
            _db_mod._stats_cache_time = 0

    threading.Thread(target=_run, daemon=True).start()
    return {"triggered": True, "msg": "爬取任务已在后台启动"}


# ── 定时爬取（APScheduler 调用）─────────────────────────────────────


def _do_crawl():
    """定时任务入口"""
    from backend.src.apps.industry_news_crawler.infrastructure.persistence import database as db

    with _status_lock:
        if _crawl_status["running"]:
            logger.warning("爬取任务已在运行，跳过本次触发")
            return
        _crawl_status["running"] = True
        _crawl_status["state"] = "running"

    logger.info("[ArticleScheduler] ===== 定时爬取开始 =====")
    started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        result = _run_scrapy_subprocess(timeout=3600)
        detail = result.get("detail", {})
        error = result.get("error", "")
        ended_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if error and not detail:
            db.add_crawl_log(started_at, ended_at, "error", 0, {"error": error})
            with _status_lock:
                _crawl_status["last_result"] = {"status": "error", "error": error}
                _crawl_status["state"] = "error"
            logger.error(f"[ArticleScheduler] 定时爬取失败: {error}")
        else:
            has_failures = any(r.get("status") == "error" for r in detail.values())
            log_status = "error" if has_failures else "success"
            if error and not has_failures:
                log_status = "partial"
            db.add_crawl_log(started_at, ended_at, log_status, result.get("total_new", 0), detail)
            with _status_lock:
                _crawl_status["last_run"] = ended_at
                _crawl_status["last_result"] = {
                    "status": log_status,
                    "detail": detail,
                    "started_at": started_at,
                    "ended_at": ended_at,
                    "total_new": result.get("total_new", 0),
                    "error": error,
                }
            logger.info("[ArticleScheduler] ===== 定时爬取完成 =====")

    except Exception as e:
        ended_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        logger.error(f"[ArticleScheduler] 定时爬取异常: {e}", exc_info=True)
        db.add_crawl_log(started_at, ended_at, "error", 0, {"error": str(e)})
        with _status_lock:
            _crawl_status["last_result"] = {"status": "error", "error": str(e)}
    finally:
        with _status_lock:
            _crawl_status["running"] = False
            _crawl_status["state"] = "idle"
        db.finish_crawl_progress()
        _db_mod._stats_cache.clear()
        _db_mod._stats_cache_time = 0


# ── 停止 / 状态 / 调度器 ──────────────────────────────────────────────


def stop_crawl():
    with _status_lock:
        if not _crawl_status["running"]:
            return {"stopped": False, "msg": "没有正在运行的爬取任务"}
    _stop_requested.set()
    with _proc_lock:
        proc = _current_proc
        proc_name = _current_proc_name
    if proc is not None:
        try:
            _terminate_process_tree(proc)
            logger.info(f"[ArticleScheduler] 已强制终止 Spider 子进程: {proc_name or proc.pid}")
        except Exception as e:
            logger.warning(f"[ArticleScheduler] 终止子进程失败: {e}")
    with _status_lock:
        _crawl_status["running"] = False
        _crawl_status["state"] = "idle"
    from backend.src.apps.industry_news_crawler.infrastructure.persistence import database as db

    db.finish_crawl_progress()
    db.reset_crawl_progress()
    _broadcast_status()
    return {"stopped": True, "msg": "已停止爬取任务"}


def get_status() -> dict:
    """获取爬虫状态"""
    with _status_lock:
        return {
            "running": _crawl_status["running"],
            "state": _crawl_status["state"],
            "last_run": _crawl_status["last_run"],
            "last_result": _crawl_status["last_result"],
            "start_error": _crawl_status["start_error"],
        }


def start_scheduler(enabled: bool, interval_hours: int):
    if not _scheduler.running:
        _scheduler.start()
    _scheduler.remove_all_jobs()
    if enabled and interval_hours > 0:
        _scheduler.add_job(
            _do_crawl,
            trigger=IntervalTrigger(hours=interval_hours),
            id="auto_crawl",
            replace_existing=True,
            max_instances=1,
        )
        logger.info(f"定时爬取已启动，间隔 {interval_hours} 小时")
    else:
        logger.info("定时爬取已关闭")


def shutdown_scheduler():
    if _scheduler.running:
        _scheduler.shutdown(wait=False)


# ── LLM 智能过滤（爬虫后置 Hook）─────────────────────────────────────


def _run_llm_filter_post_crawl() -> None:
    """
    在爬虫完成后调用 LLM 智能过滤。

    导入 scripts/llm_filter_articles.py 的 run_filter()，
    对本轮新入库的文章进行相关性判断，不相关的标记 is_junk=1。

    仅处理最近 1 天（today）的文章，与爬虫实际入库时间窗口对齐。
    不设 limit，由 run_filter 内部查询所有 pending 文章。
    """
    import sys as _sys

    # 将 scripts/ 目录加入 sys.path 以便 import
    # _PROJECT_ROOT 指向 backend/，scripts/ 在项目根目录（上一级）
    _script_dir = os.path.join(os.path.dirname(_PROJECT_ROOT), "scripts")
    if _script_dir not in _sys.path:
        _sys.path.insert(0, _script_dir)

    from llm_filter_articles import run_filter as _llm_run_filter

    from backend.src.apps.industry_news_crawler.infrastructure.config import DB_PATH

    logger.info("[ArticleScheduler] LLM 智能过滤开始, db=%s", DB_PATH)

    _stats = _llm_run_filter(
        db_path=DB_PATH,
        days=1,  # 只处理今天入库的
        limit=None,  # 不限制数量
        process_all=False,
        dry_run=False,
    )

    logger.info(
        "[ArticleScheduler] LLM 智能过滤完成: total=%d, relevant=%d, junk=%d, errors=%d, marked=%d",
        _stats["total"],
        _stats["relevant"],
        _stats["junk"],
        _stats["errors"],
        _stats["marked"],
    )
