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

from prometheus_client import Counter, Gauge, Histogram

# ── HTTP 指标 ──────────────────────────────────────────────────────────────

HTTP_REQUESTS_TOTAL = Counter(
    "http_requests",
    "Total HTTP requests",
    ["method", "endpoint", "status_code"],
)

HTTP_REQUEST_LATENCY = Histogram(
    "http_request_latency_seconds",
    "HTTP request latency in seconds",
    ["method", "endpoint"],
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
)

HTTP_SLOW_REQUESTS = Counter(
    "http_slow_requests",
    "Slow HTTP requests by severity",
    ["method", "endpoint", "severity"],
)

# ── 缓存指标 ──────────────────────────────────────────────────────────────

CACHE_HITS = Counter(
    "cache_hits",
    "Total cache hits",
    ["cache_type"],
)

CACHE_MISSES = Counter(
    "cache_misses",
    "Total cache misses",
    ["cache_type"],
)

CACHE_SIZE = Gauge(
    "cache_size",
    "Current cache entry count",
    ["cache_type"],
)

# ── 数据库指标 ──────────────────────────────────────────────────────────

DB_QUERY_DURATION = Histogram(
    "db_query_duration_seconds",
    "Database query duration in seconds",
    ["operation", "table"],
    buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
)

DB_QUERY_ERRORS = Counter(
    "db_query_errors",
    "Total database query errors",
    ["operation", "table", "error_type"],
)

# ── 系统指标 ──────────────────────────────────────────────────────────────

SYSTEM_CPU_USAGE = Gauge("system_cpu_usage_percent", "CPU usage percent")
SYSTEM_MEMORY_USAGE = Gauge("system_memory_usage_percent", "Memory usage percent")
SYSTEM_DISK_USAGE = Gauge("system_disk_usage_percent", "Disk usage percent")
SYSTEM_NETWORK_IN = Gauge("system_network_in_bytes", "Network bytes received")
SYSTEM_NETWORK_OUT = Gauge("system_network_out_bytes", "Network bytes sent")
