"""
Prometheus 监控指标注册表
=======================
全局单例，所有模块通过此模块注册和更新 Prometheus 指标。

用法：
    from backend.src.shared.core.prometheus_metrics import (
        HTTP_REQUESTS_TOTAL,
        HTTP_REQUEST_LATENCY,
        HTTP_SLOW_REQUESTS,
        CACHE_HITS_TOTAL,
        CACHE_MISSES_TOTAL,
    )

    HTTP_REQUESTS_TOTAL.labels(method="GET", endpoint="/api/users", status_code="200").inc()
"""

from __future__ import annotations

from prometheus_client import REGISTRY, Gauge, Histogram


def _reg(name: str, maker):
    """同模块被两条导入路径重复加载时，复用默认 REGISTRY 中已注册的指标，避免 Duplicated timeseries。

    生产环境模块只加载一次；但 pytest 在 rootdir + cwd 双路径下可能把本模块实例化为两个
    module 对象，各自往默认 REGISTRY 注册同名指标而冲突。这里捕获该冲突并复用已存在的指标对象。
    """
    try:
        return maker()
    except ValueError:
        # 同名指标已存在（重复导入）→ 复用，不重复注册
        return REGISTRY._names_to_collectors[name]


# ── 与 metrics.py 同名族的指标：统一 re-export（2026-12-31）────────────────────
# 根因：本模块与 backend/src/shared/core/metrics.py **两套并存**，且各自定义了
# 同名族指标（http_requests / http_slow_requests / cache_hits / cache_misses /
# db_query_duration_seconds / db_query_errors）。旧模块的 _reg 是幂等的（先查再注册），
# 新模块却是直接构造 → **谁先被导入谁成功、另一个抛**
# `ValueError: Duplicated timeseries in CollectorRegistry`
# （实测：`python -m backend.api_main` 启动即崩，API 进程起不来 → 三进程切换被阻塞）。
#
# 修法：同名族**一律以 metrics.py 为唯一真相源**，本模块只做 re-export。
# label 定义两模块逐项一致（已核对），替换后使用方（middleware / cache / db 层）
# 的 observe 调用不受影响。旧模块**独有**的指标（CACHE_SIZE / JOBS_QUEUE_DEPTH /
# EXECUTOR_QUEUE_DEPTH / SYSTEM_* / HTTP_REQUEST_LATENCY）仍在本模块定义。
from backend.src.shared.core.metrics import (  # noqa: E402,F401
    CACHE_HITS,
    CACHE_MISSES,
    DB_QUERY_ERRORS,
    HTTP_REQUESTS_TOTAL,
)

# ── HTTP 指标 ──────────────────────────────────────────────────────────────

HTTP_REQUEST_LATENCY = _reg(
    "http_request_latency_seconds",
    lambda: Histogram(
        "http_request_latency_seconds",
        "HTTP request latency in seconds",
        ["method", "endpoint"],
        buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
    ),
)

# ── 缓存指标 ──────────────────────────────────────────────────────────────

CACHE_SIZE = _reg("cache_size", lambda: Gauge("cache_size", "Current cache entry count", ["cache_type"]))

# ── 数据库指标 ──────────────────────────────────────────────────────────

# ── 作业队列指标（C6 / C9）────────────────────────────────────────────────

JOBS_QUEUE_DEPTH = _reg("jobs_queue_depth", lambda: Gauge("jobs_queue_depth", "worker_jobs 中 pending（待认领）任务数"))

EXECUTOR_QUEUE_DEPTH = _reg(
    "executor_queue_depth",
    lambda: Gauge("executor_queue_depth", "线程池待处理任务数", ["pool"]),
)

# ── 系统指标 ──────────────────────────────────────────────────────────────

SYSTEM_CPU_USAGE = _reg("system_cpu_usage_percent", lambda: Gauge("system_cpu_usage_percent", "CPU usage percent"))
SYSTEM_MEMORY_USAGE = _reg(
    "system_memory_usage_percent", lambda: Gauge("system_memory_usage_percent", "Memory usage percent")
)
SYSTEM_DISK_USAGE = _reg("system_disk_usage_percent", lambda: Gauge("system_disk_usage_percent", "Disk usage percent"))
SYSTEM_NETWORK_IN = _reg("system_network_in_bytes", lambda: Gauge("system_network_in_bytes", "Network bytes received"))
SYSTEM_NETWORK_OUT = _reg("system_network_out_bytes", lambda: Gauge("system_network_out_bytes", "Network bytes sent"))
