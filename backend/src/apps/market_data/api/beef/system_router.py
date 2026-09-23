"""
系统指标路由
爬虫控制/调度/翻译端点已迁至：
  - article_crawler.py (/api/v1/article-crawler)
  - translate.py (/api/v1/translate)
"""

# legacy: permanent — 永久保留，不迁移 DDD（ADR-005/028）

import logging

from fastapi import APIRouter, Depends

from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.responses import bad_request, success

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/system", tags=["beef-system"], dependencies=[Depends(get_current_user)])


@router.get("/metrics")
def system_metrics():
    """返回服务器 CPU/内存/磁盘/网络等实时指标（非阻塞，使用 interval=None）"""
    try:
        import os as _os
        import platform
        import sys as _sys
        import time

        import psutil

        # interval=None 是非阻塞的——返回上次调用以来的 CPU 使用率
        cpu_percent = psutil.cpu_percent(interval=None)
        cpu_count = psutil.cpu_count(logical=True)
        cpu_freq = psutil.cpu_freq()

        mem = psutil.virtual_memory()

        try:
            root_disk = psutil.disk_usage("/")
        except Exception as _exc:
            logger.exception("Suppressed error in system_router")
            root_disk = psutil.disk_usage("C:\\")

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
                logger.exception("Suppressed error in system_router")
                pass

        net = psutil.net_io_counters()

        current_proc = psutil.Process(_os.getpid())
        proc_info = {
            "total": len(psutil.pids()),
            "current": {
                "name": current_proc.name(),
                "pid": current_proc.pid,
                "num_threads": current_proc.num_threads(),
            },
        }

        boot_time = psutil.boot_time()
        uptime_seconds = int(time.time() - boot_time)

        return success(
            data={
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
        return bad_request(message="psutil 未安装，请执行: pip install psutil")
    except Exception as e:
        return bad_request(message=f"获取系统指标失败: {str(e)}")
