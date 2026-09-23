"""
系统配置相关路由
"""

import logging

from flask import Flask, request

logger = logging.getLogger(__name__)


def register_routes(app: Flask):
    """注册系统配置相关路由"""

    from beef_crawler import database as db
    from beef_crawler import translator

    from backend.src.apps.beef_crawler.schedulers import article_scheduler as sched
    from backend.src.apps.beef_crawler.spider_registry import ARTICLE_SPIDER_NAMES

    # 定时任务配置
    @app.route("/api/scheduler/config", methods=["GET"])
    def get_scheduler_config():
        return app.ok(db.get_scheduler_config())

    @app.route("/api/scheduler/config", methods=["POST"])
    def save_scheduler_config():
        body = request.get_json(force=True) or {}
        enabled = bool(body.get("enabled", True))
        interval_hours = int(body.get("interval_hours", 6))
        global_limit = int(body.get("global_limit", 10))
        per_spider_limits = body.get("per_spider_limits", {})
        show_limit_settings = bool(body.get("show_limit_settings", False))
        show_spider_schedules = bool(body.get("show_spider_schedules", False))
        proxy_enabled = bool(body.get("proxy_enabled", False))
        proxy_url = str(body.get("proxy_url", "") or "").strip()
        if proxy_enabled and not proxy_url:
            return app.err("启用代理时必须填写代理地址")
        if proxy_url and not (
            proxy_url.startswith("http://") or proxy_url.startswith("https://") or proxy_url.startswith("socks5://")
        ):
            return app.err("代理地址必须以 http://、https:// 或 socks5:// 开头")
        if interval_hours not in (1, 3, 6, 12, 24):
            return app.err("interval_hours 必须是 1/3/6/12/24 之一")
        if global_limit < 1 or global_limit > 100:
            return app.err("global_limit 必须在 1-100 之间")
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
        return app.ok(
            {
                "enabled": enabled,
                "interval_hours": interval_hours,
                "global_limit": global_limit,
                "per_spider_limits": per_spider_limits,
                "show_limit_settings": show_limit_settings,
                "show_spider_schedules": show_spider_schedules,
                "proxy_enabled": proxy_enabled,
                "proxy_url": proxy_url,
            }
        )

    # 爬虫定时配置
    @app.route("/api/spiders/schedules", methods=["GET"])
    def get_spider_schedules():
        """获取文章爬虫的定时配置（不包含海关监听爬虫）"""
        schedules = db.get_spider_schedules()
        article_set = set(ARTICLE_SPIDER_NAMES)
        schedules = [s for s in schedules if s.get("spider_name") in article_set]
        return app.ok(schedules)

    @app.route("/api/spiders/schedule/<spider_name>", methods=["POST"])
    def update_spider_schedule(spider_name):
        """更新文章爬虫的定时配置"""
        if spider_name not in ARTICLE_SPIDER_NAMES:
            return app.err("该接口仅支持文章爬虫，海关监听请使用独立监听配置")

        body = request.get_json(force=True) or {}
        enabled = body.get("enabled", True)
        interval_hours = body.get("interval_hours", 6)

        if interval_hours not in (1, 3, 6, 12, 24):
            return app.err("interval_hours 必须是 1/3/6/12/24 之一")

        db.update_spider_schedule(spider_name, enabled, interval_hours)
        return app.ok({"spider_name": spider_name, "enabled": enabled, "interval_hours": interval_hours})

    @app.route("/api/spiders/init", methods=["POST"])
    def init_spider_schedules():
        """初始化所有爬虫的默认配置"""
        body = request.get_json(force=True) or {}
        default_interval = body.get("default_interval_hours", 6)
        db.init_spider_schedules(default_interval)
        return app.ok({"msg": "爬虫定时配置已初始化", "default_interval_hours": default_interval})

    # 翻译配置
    @app.route("/api/translate/status", methods=["GET"])
    def translate_status():
        return app.ok(translator.get_engine_status())

    @app.route("/api/translate/test", methods=["POST"])
    def translate_test():
        body = request.get_json(force=True) or {}
        text = body.get("text", "Beef cattle production in Kazakhstan")
        result = translator.translate_to_zh(text)
        status = translator.get_engine_status()
        return app.ok({"original": text, "translated": result, "engine": status})

    # 服务器系统指标（供前端 server-monitor 页面使用）
    @app.route("/api/system/metrics", methods=["GET"])
    def system_metrics():
        """返回服务器 CPU/内存/磁盘/网络等实时指标"""
        try:
            import platform
            import sys as _sys
            import time

            import psutil

            # CPU
            cpu_percent = psutil.cpu_percent(interval=0.5)
            cpu_count = psutil.cpu_count(logical=True)
            cpu_freq = psutil.cpu_freq()

            # 内存
            mem = psutil.virtual_memory()

            # 磁盘（仅取第一个分区，兼容 Windows/Linux）
            try:
                root_disk = psutil.disk_usage("/")
            except Exception as _exc:
                logger.exception("Suppressed error in system")
                root_disk = psutil.disk_usage("C:\\")

            # 所有分区列表
            disk_list = []
            for part in psutil.disk_partitions(all=False):
                try:
                    usage = psutil.disk_usage(part.mountpoint)
                    disk_list.append(
                        {
                            "mountpoint": part.mountpoint,
                            "total": usage.total,
                            "used": usage.used,
                            "free": usage.free,
                            "percent": usage.percent,
                        }
                    )
                except Exception as _exc:
                    logger.exception("Suppressed error in system")
                    pass

            # 网络
            net = psutil.net_io_counters()

            # 进程
            import os as _os

            current_proc = psutil.Process(_os.getpid())
            proc_info = {
                "total": len(psutil.pids()),
                "current": {
                    "name": current_proc.name(),
                    "pid": current_proc.pid,
                    "num_threads": current_proc.num_threads(),
                },
            }

            # 系统信息
            boot_time = psutil.boot_time()
            uptime_seconds = int(time.time() - boot_time)

            return app.ok(
                {
                    "cpu": {
                        "usage": round(cpu_percent, 1),
                        "count": cpu_count,
                        "frequency": {
                            "current": round(cpu_freq.current, 1) if cpu_freq else 0,
                            "min": round(cpu_freq.min, 1) if cpu_freq else 0,
                            "max": round(cpu_freq.max, 1) if cpu_freq else 0,
                        },
                    },
                    "memory": {
                        "total": mem.total,
                        "used": mem.used,
                        "free": mem.available,
                        "percent": round(mem.percent, 1),
                    },
                    "disk": {
                        "total": root_disk.total,
                        "used": root_disk.used,
                        "free": root_disk.free,
                        "usage": round(root_disk.percent, 1),
                    },
                    "disk_list": disk_list,
                    "network": {
                        "bytes_sent": net.bytes_sent,
                        "bytes_recv": net.bytes_recv,
                        "packets_sent": net.packets_sent,
                        "packets_recv": net.packets_recv,
                    },
                    "process": proc_info,
                    "system": {
                        "platform": platform.system(),
                        "platform_release": platform.release(),
                        "hostname": platform.node(),
                        "architecture": platform.machine(),
                        "python_version": _sys.version.split()[0],
                        "uptime_seconds": uptime_seconds,
                    },
                    "uptime": uptime_seconds,
                    "load_average": list(psutil.getloadavg()) if hasattr(psutil, "getloadavg") else [0.0, 0.0, 0.0],
                }
            )
        except ImportError:
            return app.err("psutil 未安装，请执行: pip install psutil", 500)
        except Exception as e:
            return app.err(f"获取系统指标失败: {str(e)}", 500)
