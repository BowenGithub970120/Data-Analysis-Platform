"""
请求计时中间件 — 自动导出 HTTP 请求耗时到 Prometheus

与 LoggingMiddleware 解耦：
- LoggingMiddleware: 访问日志 + 审计日志 + 错误日志 → SQLite
- TimingMiddleware: 请求计时 → Prometheus metrics

特性：
- 自动统计所有非健康检查路径的请求耗时
- 慢请求告警：>1s (warn) / >5s (error) / >10s (critical)
- 按 method + endpoint 维度分组
- 与 structlog 集成（自动携带 request_id）
"""

import logging
import time
from collections.abc import Callable

from prometheus_client import Counter, Histogram
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger(__name__)

# ══════════════════════════════════════════════════════════════════════════════
# Prometheus 指标
# ══════════════════════════════════════════════════════════════════════════════

REQUEST_COUNT = Counter(
    "app_request_count_total",
    "Total processed requests (by timing middleware)",
    ["method", "endpoint", "status_code"],
)

REQUEST_LATENCY = Histogram(
    "app_request_latency_seconds",
    "Request latency in seconds (by timing middleware)",
    ["method", "endpoint"],
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0],
)

SLOW_REQUEST_COUNT = Counter(
    "app_slow_requests_total",
    "Slow request count by severity",
    ["method", "endpoint", "severity"],  # severity: warn/error/critical
)

# ══════════════════════════════════════════════════════════════════════════════
# 慢请求阈值（秒）
# ══════════════════════════════════════════════════════════════════════════════

SLOW_WARN_THRESHOLD = 1.0  # 1 秒
SLOW_ERROR_THRESHOLD = 5.0  # 5 秒
SLOW_CRITICAL_THRESHOLD = 10.0  # 10 秒

# 不计时的路径前缀
SKIP_TIMING_PREFIXES = (
    "/health",
    "/metrics",
    "/docs",
    "/redoc",
    "/openapi",
    "/favicon.ico",
)


def normalize_endpoint(path: str) -> str:
    """归一化路径（将动态 ID 替换为占位符，减少 metric 基数）。

    规则: 将路径段中的纯数字/UUID 替换为 {id}。
    例如: /api/v1/strategy/42 → /api/v1/strategy/{id}
    """
    import re

    _uuid_re = re.compile(r"^[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}$", re.IGNORECASE)
    segments = path.split("/")
    normalized = []
    for seg in segments:
        if seg.isdigit() or _uuid_re.match(seg):
            normalized.append("{id}")
        else:
            normalized.append(seg)
    return "/".join(normalized)


class RequestTimingMiddleware(BaseHTTPMiddleware):
    """请求计时中间件。

    在每个请求处理完成后，自动将耗时写入 Prometheus 指标。
    不记录请求体/响应体（由 LoggingMiddleware 负责）。
    """

    def __init__(self, app, skip_prefixes: tuple[str, ...] | None = None):
        super().__init__(app)
        self.skip_prefixes = skip_prefixes or SKIP_TIMING_PREFIXES

    def _should_time(self, path: str) -> bool:
        return not any(path.startswith(p) for p in self.skip_prefixes)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path

        if not self._should_time(path):
            return await call_next(request)

        start_time = time.perf_counter()
        status_code = 500
        endpoint = normalize_endpoint(path)

        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            duration = time.perf_counter() - start_time

            # Prometheus 指标导出
            REQUEST_COUNT.labels(
                method=request.method,
                endpoint=endpoint,
                status_code=str(status_code),
            ).inc()

            REQUEST_LATENCY.labels(
                method=request.method,
                endpoint=endpoint,
            ).observe(duration)

            # 慢请求检测
            if duration >= SLOW_CRITICAL_THRESHOLD:
                severity = "critical"
                log_level = logging.ERROR
            elif duration >= SLOW_ERROR_THRESHOLD:
                severity = "error"
                log_level = logging.ERROR
            elif duration >= SLOW_WARN_THRESHOLD:
                severity = "warn"
                log_level = logging.WARNING
            else:
                severity = ""
                log_level = None

            if severity:
                SLOW_REQUEST_COUNT.labels(
                    method=request.method,
                    endpoint=endpoint,
                    severity=severity,
                ).inc()

                if log_level is not None:
                    logger.log(
                        log_level,
                        f"慢请求: {request.method} {path} → {status_code} ({duration:.2f}s, severity={severity})",
                    )
