"""
监听爬虫调度器模块

专门负责运行监听爬虫（cifer_query、meat_import_list），
与普通新闻爬虫分开，支持两个数据源独立的运行频率。
"""

import logging
import threading
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

logger = logging.getLogger(__name__)

import contextlib  # noqa: E402

from backend.src.apps.industry_news_crawler.application.spider_registry import MONITOR_SPIDER_NAMES  # noqa: E402

_scheduler = BackgroundScheduler(timezone="Asia/Shanghai")

# 两个独立爬虫的状态
_monitor_status = {
    "cifer": {"running": False, "last_run": None},
    "meat": {"running": False, "last_run": None},
}
_status_lock = threading.Lock()

# 兼容旧代码
MONITOR_SPIDERS = MONITOR_SPIDER_NAMES

# 爬虫名称到状态键的映射
SPIDER_TO_STATUS_KEY = {
    "cifer_query": "cifer",
    "meat_import_list": "meat",
}

# 爬虫名称到日志前缀的映射
SPIDER_TO_LOG_PREFIX = {
    "cifer_query": "CIFER",
    "meat_import_list": "MEAT",
}

# 存储正在运行的子进程（用于取消）
_running_processes = {
    "cifer_query": None,
    "meat_import_list": None,
}
_process_lock = threading.Lock()


def _do_spider_crawl(spider_name: str):
    """通用爬虫任务执行函数

    Args:
        spider_name: 爬虫名称 (cifer_query/meat_import_list)
    """
    import json
    import os
    import subprocess
    import tempfile

    from backend.src.apps.industry_news_crawler.application.spider_registry import SPIDER_CLASS_PATHS
    from backend.src.apps.industry_news_crawler.domain._beef_utils import (
        get_python_executable as _get_python_executable,
    )
    from backend.src.apps.industry_news_crawler.infrastructure.spiders.runner import (
        _PROJECT_ROOT,
        _SINGLE_SPIDER_SCRIPT,
    )

    status_key = SPIDER_TO_STATUS_KEY[spider_name]
    log_prefix = SPIDER_TO_LOG_PREFIX[spider_name]

    with _status_lock:
        if _monitor_status[status_key]["running"]:
            logger.warning(f"[{log_prefix}] 任务已在运行，跳过本次触发")
            return
        _monitor_status[status_key]["running"] = True

    # 初始化进度（前端立即可以获取到）
    spider_key = spider_name.replace("cifer_query", "cifer").replace("meat_import_list", "meat")
    try:
        from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.monitor_db import (
            update_monitor_progress,
        )

        update_monitor_progress(spider_key, running=True, progress=0, current_page=0, total_pages=0)
    except Exception as e:
        logger.error(f"[{log_prefix}] 进度初始化失败: {e}")
    # Redis 实时推送进度初始化
    try:
        from backend.src.apps.industry_news_crawler.infrastructure.messaging.redis_bridge import (
            publish_monitor_progress,
        )

        publish_monitor_progress(
            {
                "spider_key": spider_key,
                "running": True,
                "progress": 0,
                "current_page": 0,
                "total_pages": 0,
                "event": "start",
            }
        )
    except Exception as _exc:
        logger.exception("Suppressed error in monitor_scheduler")
        pass

    logger.info(f"[{log_prefix}] ===== {log_prefix}任务开始 =====")
    datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    script_file = None
    proc = None

    try:
        # 创建临时脚本文件
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", encoding="utf-8", delete=False) as f:
            f.write(_SINGLE_SPIDER_SCRIPT)
            script_file = f.name

        # 启动子进程（使用与 article_scheduler 相同的解释器检测，确保 venv 正确）
        python_exe = _get_python_executable()

        # 构建子进程参数
        cmd_args = [
            python_exe,
            script_file,
            _PROJECT_ROOT,
            spider_name,
            json.dumps(SPIDER_CLASS_PATHS),  # 注入注册表，消除子进程硬编码
        ]

        # CIFER 爬虫：从 DB 读取 cifer_categories 配置并传递给子进程
        if spider_name == "cifer_query":
            cifer_categories = ["0101"]  # 默认值
            try:
                from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.monitor_db import (
                    get_monitor_schedule_config,
                )

                schedule_cfg = get_monitor_schedule_config()
                cifer_categories = schedule_cfg.get("cifer_categories", ["0101"])
            except Exception as e:
                logger.warning(f"[CIFER] 读取类别配置失败，使用默认值: {e}")
            cmd_args.append(json.dumps(cifer_categories))

        proc = subprocess.Popen(
            cmd_args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=_PROJECT_ROOT,
            stdin=subprocess.DEVNULL,  # 断开 stdin，防止 Windows Twisted 死锁
        )

        # 保存进程引用到全局字典（用于取消）
        with _process_lock:
            _running_processes[spider_name] = proc

        # 等待进程完成（动态超时：CIFER 水产品上千页，按类别数计算）
        _timeout = 600
        if spider_name == "cifer_query":
            try:
                _cats = json.loads(cmd_args[-1]) if cmd_args[-1].startswith("[") else ["0101"]
                _timeout = len(_cats) * 3600 + 600  # 每类别 1 小时 + 10 分钟缓冲
            except Exception as _exc:
                logger.exception("Suppressed error in monitor_scheduler")
                _timeout = 7200  # 兜底 2 小时
        try:
            stdout_bytes, stderr_bytes = proc.communicate(timeout=_timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            stdout_bytes, stderr_bytes = proc.communicate()
            logger.error(f"[{log_prefix}] 任务运行超时（>{_timeout}s）")
        finally:
            # 清理进程引用
            with _process_lock:
                if _running_processes.get(spider_name) is proc:
                    _running_processes[spider_name] = None

        # 解析输出
        stdout_text = stdout_bytes.decode("utf-8", errors="replace")
        stderr_text = stderr_bytes.decode("utf-8", errors="replace")

        if stderr_text:
            for line in stderr_text.splitlines():
                if line.strip():
                    logger.info(f"[{log_prefix}] {line}")

        # 找最后一行 JSON 输出
        result = {"status": "error", "error": "未知错误"}
        for line in reversed(stdout_text.splitlines()):
            line = line.strip()
            if line.startswith("{"):
                try:
                    result = json.loads(line)
                    result["spider"] = spider_name
                    break
                except json.JSONDecodeError:
                    pass

        ended_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with _status_lock:
            _monitor_status[status_key]["last_run"] = ended_at

        if result.get("status") == "ok":
            logger.info(f"[{log_prefix}] 任务完成，获取 {result.get('items', 0)} 条数据")
            # 变化检测已在子进程内（写入前读取旧快照后）完成，此处无需重复调用
            changes = result.get("changes", {})
            if changes.get("total", 0) > 0:
                logger.info(
                    f"[{log_prefix}] 变化汇总: 新增={changes.get('new_count', 0)}, "
                    f"取消={changes.get('removed_count', 0)}, 变更={changes.get('updated_count', 0)}"
                )
        else:
            logger.error(f"[{log_prefix}] 任务失败: {result.get('error', 'unknown')}")

    except Exception as e:
        ended_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        logger.error(f"[{log_prefix}] 任务异常: {e}", exc_info=True)
    finally:
        with _status_lock:
            _monitor_status[status_key]["running"] = False
        # 清理临时文件
        if script_file and os.path.exists(script_file):
            with contextlib.suppress(Exception):
                os.unlink(script_file)
        # 重置进度（仅 CIFER 使用进度追踪）
        try:
            from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.monitor_db import (
                reset_monitor_progress,
            )

            if spider_name == "cifer_query":
                reset_monitor_progress("cifer")
        except Exception as pe:
            logger.error(f"[{log_prefix}] 重置进度失败: {pe}")
        # Redis 通知任务结束
        try:
            from backend.src.apps.industry_news_crawler.infrastructure.messaging.redis_bridge import (
                publish_monitor_progress,
            )

            publish_monitor_progress(
                {
                    "spider_key": spider_key,
                    "running": False,
                    "progress": 100,
                    "event": "finish",
                }
            )
        except Exception as _exc:
            logger.exception("Suppressed error in monitor_scheduler")
            pass


def trigger_manual(spider_name: str = None) -> dict:
    """手动触发监听爬虫（非阻塞）

    Args:
        spider_name: 指定爬虫名称 (cifer_query/meat_import_list)
                     如果为 None，则触发所有爬虫

    Returns:
        dict: {"triggered": bool, "msg": str}
    """
    if spider_name is not None and spider_name not in MONITOR_SPIDER_NAMES:
        return {"triggered": False, "msg": f"未知爬虫: {spider_name}，有效值: {MONITOR_SPIDER_NAMES}"}

    spiders_to_run = [spider_name] if spider_name else list(MONITOR_SPIDER_NAMES)

    for spider in spiders_to_run:
        t = threading.Thread(target=_do_spider_crawl, args=(spider,), daemon=True)
        t.start()

    return {"triggered": True, "msg": f"已触发: {spiders_to_run}"}


def cancel_crawl(spider_name: str) -> dict:
    """取消正在运行的爬虫任务

    Args:
        spider_name: 爬虫名称 (cifer_query/meat_import_list)

    Returns:
        dict: {"cancelled": bool, "message": str}
    """
    if spider_name not in MONITOR_SPIDER_NAMES:
        return {"cancelled": False, "message": f"未知爬虫: {spider_name}"}

    with _process_lock:
        proc = _running_processes.get(spider_name)

    if not proc or proc.poll() is not None:
        return {"cancelled": False, "message": "爬虫未在运行或已完成"}

    try:
        proc.kill()
        proc.wait(timeout=5)
        with _process_lock:
            _running_processes[spider_name] = None

        # 重置运行状态
        status_key = SPIDER_TO_STATUS_KEY[spider_name]
        with _status_lock:
            _monitor_status[status_key]["running"] = False

        log_prefix = SPIDER_TO_LOG_PREFIX[spider_name]
        logger.info(f"[{log_prefix}] 用户取消爬取任务")

        # 重置进度
        try:
            from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.monitor_db import (
                reset_monitor_progress,
            )

            if spider_name == "cifer_query":
                reset_monitor_progress("cifer")
        except Exception as pe:
            logger.error(f"[{log_prefix}] 重置进度失败: {pe}")

        return {"cancelled": True, "message": "已取消爬取任务"}
    except Exception as e:
        logger.error(f"[{log_prefix}] 取消爬取失败: {e}", exc_info=True)
        return {"cancelled": False, "message": f"取消失败: {str(e)}"}


def get_status() -> dict:
    """获取所有爬虫的运行状态（包含进度）"""
    from backend.src.apps.industry_news_crawler.infrastructure.persistence.db_modules.monitor_db import (
        get_monitor_progress,
    )

    progress = get_monitor_progress()

    with _status_lock:
        return {
            "cifer": {
                "running": _monitor_status["cifer"]["running"],
                "last_run": _monitor_status["cifer"]["last_run"],
                "progress": progress["cifer"]["progress"],
                "current_page": progress["cifer"]["current_page"],
                "total_pages": progress["cifer"]["total_pages"],
            },
            "meat": {
                "running": _monitor_status["meat"]["running"],
                "last_run": _monitor_status["meat"]["last_run"],
                "progress": progress["meat"]["progress"],
                "current_page": progress["meat"]["current_page"],
                "total_pages": progress["meat"]["total_pages"],
            },
        }


def start_scheduler(config: dict):
    """启动/重启监听调度器

    Args:
        config: 调度配置，包含两个数据源的开关和频率
            {
                "enabled": bool,
                "cifer_enabled": bool,
                "cifer_interval_hours": float,
                "meat_enabled": bool,
                "meat_interval_hours": float,
            }
    """
    # 先关闭所有现有任务
    if _scheduler.running:
        _scheduler.remove_all_jobs()
    else:
        _scheduler.start()

    # 添加 CIFER 查询任务
    if config.get("enabled") and config.get("cifer_enabled") and config.get("cifer_interval_hours", 24) > 0:
        _scheduler.add_job(
            lambda: _do_spider_crawl("cifer_query"),
            trigger=IntervalTrigger(hours=config["cifer_interval_hours"]),
            id="cifer_monitor",
            replace_existing=True,
            max_instances=1,
        )
        logger.info(f"CIFER查询定时任务已启动，间隔 {config['cifer_interval_hours']} 小时")
    else:
        logger.info("CIFER查询定时任务已关闭")

    # 添加输华肉类名单任务
    if config.get("enabled") and config.get("meat_enabled") and config.get("meat_interval_hours", 24) > 0:
        _scheduler.add_job(
            lambda: _do_spider_crawl("meat_import_list"),
            trigger=IntervalTrigger(hours=config["meat_interval_hours"]),
            id="meat_monitor",
            replace_existing=True,
            max_instances=1,
        )
        logger.info(f"输华肉类名单定时任务已启动，间隔 {config['meat_interval_hours']} 小时")
    else:
        logger.info("输华肉类名单定时任务已关闭")


def restart_scheduler(config: dict):
    """动态更新监听调度配置"""
    start_scheduler(config)


def shutdown_scheduler():
    if _scheduler.running:
        _scheduler.shutdown(wait=False)
