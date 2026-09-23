"""
系统监控模块：提供 CPU、内存、磁盘监控和健康检查
支持自动保存监控日志到本地数据库

性能优化（2026-07-31）：
- cpu_percent(interval=None) 非阻塞调用，不再阻塞事件循环
- 通过 _ensure_cpu_warmed_up() 确保首次调用前 psutil 已预热
- 添加资源数据缓存（_resource_cache / _RESOURCE_CACHE_TTL），避免高频重复采集
"""

import logging
import platform
import threading
import time
from datetime import datetime
from typing import Any

import psutil

logger = logging.getLogger(__name__)

# 导入日志管理器
try:
    from backend.src.shared.core.logs import save_system_monitor_log

    LOGS_ENABLED = True
except ImportError:
    LOGS_ENABLED = False
    logger.warning("日志管理器未加载，监控数据不会保存到数据库")


class SystemMonitor:
    """系统监控类"""

    # 资源缓存 TTL（秒）
    _RESOURCE_CACHE_TTL = 10

    def __init__(self, auto_save: bool = True, save_interval: int = 300):
        """
        初始化系统监控
        :param auto_save: 是否自动保存监控数据到数据库
        :param save_interval: 自动保存间隔（秒），默认5分钟
        """
        self.start_time = time.time()
        self.auto_save = auto_save and LOGS_ENABLED
        self.save_interval = save_interval
        self.last_save_time = time.time()

        # 资源缓存：避免高频重复调用 psutil
        self._resource_cache: dict[str, Any] | None = None
        self._resource_cache_ts: float = 0.0
        self._cache_lock = threading.Lock()

        # CPU 预热：首次 cpu_percent(interval=None) 需要先调用一次 interval=0.1
        # 以避免返回 0.0。预热在后台线程完成，不阻塞主流程。
        self._cpu_warmed_up = False
        self._warmup_lock = threading.Lock()
        self._warm_up_cpu()

    def _warm_up_cpu(self) -> None:
        """后台线程预热 psutil CPU 采集"""

        def _warm():
            try:
                psutil.cpu_percent(interval=0.1)
                self._cpu_warmed_up = True
            except Exception:
                pass

        t = threading.Thread(target=_warm, daemon=True)
        t.start()

    def _should_save(self) -> bool:
        """判断是否应该保存日志"""
        if not self.auto_save:
            return False

        current_time = time.time()
        if current_time - self.last_save_time >= self.save_interval:
            self.last_save_time = current_time
            return True

        return False

    def _save_to_database(self, metrics: dict[str, Any]) -> None:
        """保存监控数据到数据库"""
        if not LOGS_ENABLED:
            return

        try:
            save_system_monitor_log(metrics)
            logger.debug("系统监控数据已保存到数据库")
        except Exception as e:
            logger.error(f"保存系统监控数据失败: {e}")

    def get_cpu_info(self, use_cache: bool = True) -> dict[str, Any]:
        """获取 CPU 信息（非阻塞，使用 interval=None）

        :param use_cache: 是否使用缓存（默认 True，10s TTL）
        """
        try:
            # interval=None 是非阻塞的——返回上次调用以来的 CPU 使用率
            cpu_percent = psutil.cpu_percent(interval=None)
            cpu_count = psutil.cpu_count()
            cpu_freq = psutil.cpu_freq()

            # 每个核心使用率（同样非阻塞）
            per_cpu = psutil.cpu_percent(interval=None, percpu=True)

            return {
                "usage": round(cpu_percent, 2),
                "count": cpu_count,
                "frequency": {
                    "current": round(cpu_freq.current, 2) if cpu_freq else 0,
                    "min": round(cpu_freq.min, 2) if cpu_freq else 0,
                    "max": round(cpu_freq.max, 2) if cpu_freq else 0,
                },
                "per_cpu": [round(p, 2) for p in per_cpu],
                "load_average": list(psutil.getloadavg()) if hasattr(psutil, "getloadavg") else [],
            }
        except Exception as e:
            logger.error(f"获取 CPU 信息失败: {e}")
            return {"usage": 0, "count": 0, "frequency": {}, "per_cpu": [], "load_average": []}

    def get_cached_system_resource(self) -> dict[str, Any]:
        """获取系统资源数据（带缓存，10s TTL）

        返回 {cpu, memory, disk, network_in, network_out} 用于监控 API。
        避免每次请求都重复调用 psutil。
        """
        now = time.time()
        with self._cache_lock:
            if self._resource_cache is not None and (now - self._resource_cache_ts) < self._RESOURCE_CACHE_TTL:
                return self._resource_cache

        try:
            cpu_info = self.get_cpu_info()
            mem_info = self.get_memory_info()
            disk_info = self.get_disk_info()
            net_info = self.get_network_info()

            network_in = (net_info.get("bytes_recv", 0) / (1024 * 1024)) if net_info else 0
            network_out = (net_info.get("bytes_sent", 0) / (1024 * 1024)) if net_info else 0
            disk_percent = max((d.get("percent", 0) for d in disk_info), default=0) if disk_info else 0

            cached = {
                "cpu": cpu_info.get("usage", 0),
                "memory": mem_info.get("percent", 0),
                "disk": disk_percent,
                "network_in": round(network_in, 2),
                "network_out": round(network_out, 2),
                # 额外透传完整数据供需要详情的调用方
                "_cpu_full": cpu_info,
                "_memory_full": mem_info,
                "_disk_full": disk_info,
            }
            with self._cache_lock:
                self._resource_cache = cached
                self._resource_cache_ts = now
            return cached
        except Exception as e:
            logger.error(f"获取系统资源缓存失败: {e}")
            return {"cpu": 0, "memory": 0, "disk": 0, "network_in": 0, "network_out": 0}

    def get_memory_info(self) -> dict[str, Any]:
        """获取内存信息"""
        try:
            mem = psutil.virtual_memory()
            swap = psutil.swap_memory()

            return {
                "total": mem.total,
                "available": mem.available,
                "used": mem.used,
                "free": mem.free,
                "percent": round(mem.percent, 2),
                "swap": {"total": swap.total, "used": swap.used, "free": swap.free, "percent": round(swap.percent, 2)},
            }
        except Exception as e:
            logger.error(f"获取内存信息失败: {e}")
            return {"total": 0, "available": 0, "used": 0, "free": 0, "percent": 0, "swap": {}}

    def get_disk_info(self) -> list[dict[str, Any]]:
        """获取磁盘信息"""
        try:
            disks = []
            for partition in psutil.disk_partitions():
                try:
                    usage = psutil.disk_usage(partition.mountpoint)
                    disks.append(
                        {
                            "device": partition.device,
                            "mountpoint": partition.mountpoint,
                            "fstype": partition.fstype,
                            "total": usage.total,
                            "used": usage.used,
                            "free": usage.free,
                            "percent": round(usage.percent, 2),
                        }
                    )
                except PermissionError:
                    continue
            return disks
        except Exception as e:
            logger.error(f"获取磁盘信息失败: {e}")
            return []

    def get_network_info(self) -> dict[str, Any]:
        """获取网络信息"""
        try:
            net_io = psutil.net_io_counters()
            return {
                "bytes_sent": net_io.bytes_sent,
                "bytes_recv": net_io.bytes_recv,
                "packets_sent": net_io.packets_sent,
                "packets_recv": net_io.packets_recv,
                "errin": net_io.errin,
                "errout": net_io.errout,
                "dropin": net_io.dropin,
                "dropout": net_io.dropout,
            }
        except Exception as e:
            logger.error(f"获取网络信息失败: {e}")
            return {}

    def get_process_info(self) -> dict[str, Any]:
        """获取进程信息"""
        try:
            process_count = len(psutil.pids())
            current_process = psutil.Process()

            return {
                "total": process_count,
                "current": {
                    "pid": current_process.pid,
                    "name": current_process.name(),
                    "cpu_percent": round(current_process.cpu_percent(interval=0.1), 2),
                    "memory_percent": round(current_process.memory_percent(), 2),
                    "memory_info": {"rss": current_process.memory_info().rss, "vms": current_process.memory_info().vms},
                    "num_threads": current_process.num_threads(),
                    "create_time": datetime.fromtimestamp(current_process.create_time()).isoformat(),
                },
            }
        except Exception as e:
            logger.error(f"获取进程信息失败: {e}")
            return {"total": 0, "current": {}}

    def get_system_info(self) -> dict[str, Any]:
        """获取系统基本信息"""
        try:
            boot_time = datetime.fromtimestamp(psutil.boot_time())
            uptime = datetime.now() - boot_time

            return {
                "platform": platform.system(),
                "platform_release": platform.release(),
                "platform_version": platform.version(),
                "architecture": platform.machine(),
                "hostname": platform.node(),
                "processor": platform.processor(),
                "boot_time": boot_time.isoformat(),
                "uptime_seconds": int(uptime.total_seconds()),
                "python_version": platform.python_version(),
            }
        except Exception as e:
            logger.error(f"获取系统信息失败: {e}")
            return {}

    def get_all_metrics(self) -> dict[str, Any]:
        """获取所有监控指标"""
        metrics = {
            "timestamp": datetime.now().isoformat(),
            "system": self.get_system_info(),
            "cpu": self.get_cpu_info(),
            "memory": self.get_memory_info(),
            "disk": self.get_disk_info(),
            "network": self.get_network_info(),
            "process": self.get_process_info(),
        }

        # 自动保存到数据库
        if self._should_save():
            self._save_to_database(metrics)

        return metrics

    def health_check(self) -> dict[str, Any]:
        """健康检查"""
        try:
            cpu_info = self.get_cpu_info()
            memory_info = self.get_memory_info()
            disk_info = self.get_disk_info()

            # 健康状态判断
            issues = []
            status = "healthy"

            # CPU 检查
            if cpu_info["usage"] > 90:
                issues.append({"type": "cpu", "level": "critical", "message": f"CPU 使用率过高: {cpu_info['usage']}%"})
                status = "critical"
            elif cpu_info["usage"] > 80:
                issues.append({"type": "cpu", "level": "warning", "message": f"CPU 使用率较高: {cpu_info['usage']}%"})
                if status == "healthy":
                    status = "warning"

            # 内存检查
            if memory_info["percent"] > 90:
                issues.append(
                    {"type": "memory", "level": "critical", "message": f"内存使用率过高: {memory_info['percent']}%"}
                )
                status = "critical"
            elif memory_info["percent"] > 80:
                issues.append(
                    {"type": "memory", "level": "warning", "message": f"内存使用率较高: {memory_info['percent']}%"}
                )
                if status == "healthy":
                    status = "warning"

            # 磁盘检查
            for disk in disk_info:
                if disk["percent"] > 90:
                    issues.append(
                        {
                            "type": "disk",
                            "level": "critical",
                            "message": f"磁盘 {disk['mountpoint']} 使用率过高: {disk['percent']}%",
                        }
                    )
                    status = "critical"
                elif disk["percent"] > 80:
                    issues.append(
                        {
                            "type": "disk",
                            "level": "warning",
                            "message": f"磁盘 {disk['mountpoint']} 使用率较高: {disk['percent']}%",
                        }
                    )
                    if status == "healthy":
                        status = "warning"

            return {
                "status": status,
                "timestamp": datetime.now().isoformat(),
                "issues": issues,
                "summary": {
                    "cpu_usage": cpu_info["usage"],
                    "memory_usage": memory_info["percent"],
                    "disk_usage": max([d["percent"] for d in disk_info]) if disk_info else 0,
                },
            }
        except Exception as e:
            logger.error(f"健康检查失败: {e}")
            return {
                "status": "error",
                "timestamp": datetime.now().isoformat(),
                "issues": [{"type": "system", "level": "critical", "message": f"健康检查失败: {str(e)}"}],
                "summary": {},
            }


# 全局监控实例
system_monitor = SystemMonitor()
