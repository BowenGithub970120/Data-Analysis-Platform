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

    HTTP_REQUESTS_TOTAL.labels(method="GET", endpoint="/api/v1/users", status_code="200").inc()
"""

from __future__ import annotations

from prometheus_client import REGISTRY, Counter, Gauge, Histogram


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


# ── HTTP 指标 ──────────────────────────────────────────────────────────────

HTTP_REQUESTS_TOTAL = _reg(
    "http_requests",
    lambda: Counter(
        "http_requests",
        "Total HTTP requests",
        ["method", "endpoint", "status_code"],
    ),
)

HTTP_REQUEST_LATENCY = _reg(
    "http_request_latency_seconds",
    lambda: Histogram(
        "http_request_latency_seconds",
        "HTTP request latency in seconds",
        ["method", "endpoint"],
        buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
    ),
)

HTTP_SLOW_REQUESTS = _reg(
    "http_slow_requests",
    lambda: Counter(
        "http_slow_requests",
        "Slow HTTP requests by severity",
        ["method", "endpoint", "severity"],
    ),
)

# ── 缓存指标 ──────────────────────────────────────────────────────────────

CACHE_HITS = _reg("cache_hits", lambda: Counter("cache_hits", "Total cache hits", ["cache_type"]))

CACHE_MISSES = _reg("cache_misses", lambda: Counter("cache_misses", "Total cache misses", ["cache_type"]))

CACHE_SIZE = _reg("cache_size", lambda: Gauge("cache_size", "Current cache entry count", ["cache_type"]))

# ── 数据库指标 ──────────────────────────────────────────────────────────

DB_QUERY_DURATION = _reg(
    "db_query_duration_seconds",
    lambda: Histogram(
        "db_query_duration_seconds",
        "Database query duration in seconds",
        ["operation", "table"],
        buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
    ),
)

DB_QUERY_ERRORS = _reg(
    "db_query_errors",
    lambda: Counter(
        "db_query_errors",
        "Total database query errors",
        ["operation", "table", "error_type"],
    ),
)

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
