"""
Prometheus Metrics 模块
提供系统运行时指标采集

指标类型：
- HTTP 请求计数、延迟、错误率（P50/P95/P99）
- 缓存命中率
- 活跃连接数
- 慢请求分级计数
- 数据库查询性能

访问方式：
  GET /metrics  # Prometheus 抓取格式

Phase 1 增强（2026-05）：
- Summary 指标：直接计算 P50/P95/P99
- 扩展 Histogram buckets：更好覆盖请求分布
- 慢请求分级：warn(>1s)/error(>5s)/critical(>10s)
- 缓存命中率自动导出
- 数据库查询监控

依赖：
  pip install prometheus-client
"""

import logging
import time
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path
from threading import Thread
from typing import TYPE_CHECKING

logger = logging.getLogger(__name__)

from fastapi import Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    Info,
    Summary,
    generate_latest,
)

if TYPE_CHECKING:
    from backend.src.shared.core.cache import CacheManager

# ══════════════════════════════════════════════════════════════════════════════
# 指标定义
# ══════════════════════════════════════════════════════════════════════════════

# ── HTTP 请求指标 ─────────────────────────────────────────────────────────────

# Counter: 请求总数（按 method/endpoint/status 维度）
HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status_code"],
)

# Histogram: 请求延迟（扩展 buckets，覆盖慢请求分布）
# 细粒度 buckets: 5ms → 10ms → 25ms → 50ms → 100ms → 250ms → 500ms → 1s → 2.5s → 5s → 10s
HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

# Summary: 直接计算 P50/P95/P99（更精确的百分位数，不依赖 histogram_quantile）
HTTP_REQUEST_LATENCY_SUMMARY = Summary(
    "http_request_latency_summary_seconds",
    "HTTP request latency summary with direct P50/P95/P99",
    ["method", "endpoint"],
)

# ── V0.3 量化模块最小度量（口径见 docs/project/quant-metrics-baseline.md）────
# origin: user（经 /api/backtrader/run 的用户发起）/ backend_in_process / mock
# result: success / failure
# 说明：查询 P95 与可用率复用既有 HTTP_REQUEST_LATENCY_SUMMARY / HTTP_REQUESTS_TOTAL，
#       不重复注册指标；本 Counter 只补「回测发起数」这一缺口。
BACKTEST_RUN_TOTAL = Counter(
    "quant_backtest_run_total",
    "Total backtest run attempts by origin and result",
    ["origin", "result"],
)

# ── 慢请求分级指标 ────────────────────────────────────────────────────────────

# Counter: 慢请求计数（按严重级别）
SLOW_REQUESTS = Counter(
    "http_slow_requests_total",
    "Slow requests by severity level",
    ["method", "endpoint", "severity"],
)
# severity: warn (>1s), error (>5s), critical (>10s)

# Gauge: 当前正在处理的慢请求数
SLOW_REQUESTS_IN_FLIGHT = Gauge(
    "http_slow_requests_in_flight",
    "Number of slow requests currently being processed",
    ["severity"],
)

# ── 缓存指标 ─────────────────────────────────────────────────────────────────

CACHE_HITS = Counter(
    "cache_hits_total",
    "Total cache hits",
    ["cache_type"],  # memory, redis
)

CACHE_MISSES = Counter(
    "cache_misses_total",
    "Total cache misses",
    ["cache_type"],
)

# Summary: 缓存命中率（按 cache_type）
CACHE_HIT_RATE = Summary(
    "cache_hit_rate",
    "Cache hit rate summary",
    ["cache_type"],
)

# ── 活跃请求数 ────────────────────────────────────────────────────────────────

ACTIVE_REQUESTS = Gauge(
    "active_requests",
    "Number of active requests",
)

# ── 系统指标 ─────────────────────────────────────────────────────────────────

APP_START_TIME = Gauge(
    "app_start_time_seconds",
    "Application start time (Unix timestamp)",
)

APP_VERSION = Info(
    "app",
    "Application info",
)

# ── 数据库指标（Phase 1 新增）────────────────────────────────────────────────

DB_QUERY_DURATION_SECONDS = Histogram(
    "db_query_duration_seconds",
    "Database query duration in seconds",
    ["operation", "table"],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)

DB_QUERY_ERRORS = Counter(
    "db_query_errors_total",
    "Total database query errors",
    ["operation", "table", "error_type"],
)

DB_CONNECTIONS_ACTIVE = Gauge(
    "db_connections_active",
    "Number of active database connections",
)

# ── SQLite 锁与慢查询指标（ADR-041 三强制指标之二、之三）──────────────────────
#
# 背景：`engine.py:50-58` 用 StaticPool —— 全进程一条连接被 FastAPI 线程池、
# asyncio.to_thread 默认执行器、调度线程共用，且 connect_args 未设 busy_timeout，
# SQLite 默认 5s 后即抛 "database is locked"。症状是随机 500，但**此前没有任何
# 锁等待指标**，所以只能靠翻日志，最终表现为"重启一下就好了"。
# 这三个指标的作用就是让"锁"从不可观测变成可归因。见
# deliverables/gstack/architecture-blueprint-2026-09-25.md 链条 A。

DB_LOCK_WAIT_TOTAL = Counter(
    "sqlite_lock_wait_total",
    "SQLite lock waits (OperationalError: database is locked)",
    ["db"],
)

DB_SLOW_QUERY_TOTAL = Counter(
    "sql_slow_query_total",
    "SQL statements slower than the slow threshold",
    ["db", "threshold"],
)

DB_WRITE_TXN_DURATION_SECONDS = Histogram(
    "db_write_txn_duration_seconds",
    "Write transaction duration in seconds",
    ["db"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0),
)

# 埋点覆盖率自曝：值 = 走已插桩路径的连接占全仓裸 sqlite3.connect 的估计比例。
# ⚠️ 不写这个会误导人：只覆盖 15% 的指标会让你信一个偏低的锁等待读数
# （"锁等待只有 5 次/天"实际是 15% 采样的 5 次）。改动插桩范围时同步改这个值。
SQL_METRICS_COVERAGE = Gauge(
    "sql_metrics_coverage_ratio",
    "Fraction of sqlite connections going through instrumented paths (self-declared)",
    ["scope"],
)

SLOW_QUERY_THRESHOLD_SECONDS = 0.5

# ── 装配期指标（ADR-042：静默降级可观测）─────────────────────────────────────

ROUTER_IMPORT_FAILURES = Counter(
    "router_import_failures_total",
    "Router module import failures during assembly",
    ["module", "kind"],  # kind: error | stale
)

# ── 连接模型开关（D01 / ADR-035）─────────────────────────────────────────────
# 这个开关是 D03/D04（4 人日 🔴）的**分钟级回滚手段**。如果"当前跑在哪个连接模式"
# 只能翻启动日志，真出事时没人敢用它回滚 —— 三样东西必须能从外部看到：
# 生效模式是什么、是否处于降级、是否有人把它配错了。
# ⚠️ label 一律用**枚举字面量**（见 db_conn_mode.REASON_*）。把原始环境变量值
# 塞进 label 是基数爆炸的经典写法，这里禁止。

DB_CONN_MODE = Gauge(
    "db_conn_mode",
    "Effective SQLite connection mode (1 = active)",
    ["mode", "source"],  # mode: static|threaded；source: env|default
)

DB_CONN_MODE_DEGRADED = Gauge(
    "db_conn_mode_degraded",
    "1 when the requested connection mode is not in effect (unimplemented or invalid value)",
)

DB_CONN_MODE_INVALID_TOTAL = Counter(
    "db_conn_mode_invalid_total",
    "Times DB_CONN_MODE was set to an unrecognized value (fallback: static)",
    ["reason"],  # reason: unknown_token（枚举，绝不放原始值）
)

PROCESS_ROLE = Gauge(
    "process_role",
    "Effective process role (1 = active). Roles: all|api|scheduler|worker",
    ["role", "source"],  # source: env|default（枚举，绝不放原始值）
)

PROCESS_ROLE_INVALID_TOTAL = Counter(
    "process_role_invalid_total",
    "Times PROCESS_ROLE was set to an unrecognized value (fallback: all)",
    ["reason"],  # reason: unknown_token
)

# ── 外部 API 指标（Phase 1 新增）─────────────────────────────────────────────

EXTERNAL_API_DURATION_SECONDS = Histogram(
    "external_api_duration_seconds",
    "External API call duration in seconds",
    ["provider", "endpoint"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0),
)

EXTERNAL_API_ERRORS = Counter(
    "external_api_errors_total",
    "Total external API errors",
    ["provider", "endpoint", "error_code"],
)

# ── 内部状态（不直接暴露）─────────────────────────────────────────────────────

# 用于缓存命中率导出
_cache_manager_ref: "CacheManager | None" = None
_slow_thresholds = {"warn": 1.0, "error": 5.0, "critical": 10.0}


# ══════════════════════════════════════════════════════════════════════════════
# 初始化
# ══════════════════════════════════════════════════════════════════════════════


def init_app_metrics(
    version: str = "1.0.0",
    cache_manager: "CacheManager | None" = None,
) -> None:
    """
    初始化应用指标（启动时调用）

    Args:
        version: 应用版本号
        cache_manager: CacheManager 实例（用于缓存统计导出）
    """
    global _cache_manager_ref
    APP_START_TIME.set(time.time())
    APP_VERSION.info({"version": version, "service": "art-backend"})

    if cache_manager:
        _cache_manager_ref = cache_manager
        # 启动后台线程定期导出缓存指标
        _start_cache_stats_exporter()


def _start_cache_stats_exporter() -> None:
    """启动后台线程，每 30 秒导出缓存统计到 Prometheus"""

    def _export_loop() -> None:
        while True:
            try:
                time.sleep(30)
                if _cache_manager_ref:
                    stats = _cache_manager_ref.get_stats()
                    # 导出 L1 统计
                    l1 = stats.get("l1", {})
                    _record_cache_from_stats(
                        "memory",
                        l1.get("hit_count", 0),
                        l1.get("miss_count", 0),
                    )
                    # 导出 L2 统计
                    l2 = stats.get("l2", {})
                    if l2.get("available"):
                        _record_cache_from_stats(
                            "redis",
                            l2.get("hit_count", 0),
                            l2.get("miss_count", 0),
                        )
            except Exception as _exc:
                logger.exception("Suppressed error in metrics")
                pass  # 后台线程，静默处理

    thread = Thread(target=_export_loop, daemon=True)
    thread.start()


def _record_cache_from_stats(cache_type: str, hits: int, misses: int) -> None:
    """从累计统计值记录缓存命中率（用于 Prometheus 增量计算）"""
    total = hits + misses
    if total > 0:
        rate = hits / total
        CACHE_HIT_RATE.labels(cache_type=cache_type).observe(rate)


# ══════════════════════════════════════════════════════════════════════════════
# 辅助函数
# ══════════════════════════════════════════════════════════════════════════════


def record_request(
    method: str,
    path: str,
    status_code: int,
    duration: float,
) -> None:
    """
    记录 HTTP 请求指标（同时更新 Histogram + Summary）

    Args:
        method: HTTP 方法
        path: 请求路径（会规范化）
        status_code: HTTP 状态码
        duration: 请求耗时（秒）
    """
    # 规范化路径（移除动态参数）
    normalized_path = _normalize_path(path)

    # ── Counter: 请求总数 ──────────────────────────────────────────────────
    HTTP_REQUESTS_TOTAL.labels(
        method=method,
        endpoint=normalized_path,
        status_code=str(status_code),
    ).inc()

    # ── Histogram: 延迟分布 ─────────────────────────────────────────────────
    HTTP_REQUEST_DURATION_SECONDS.labels(
        method=method,
        endpoint=normalized_path,
    ).observe(duration)

    # ── Summary: 直接百分位数 ───────────────────────────────────────────────
    HTTP_REQUEST_LATENCY_SUMMARY.labels(
        method=method,
        endpoint=normalized_path,
    ).observe(duration)

    # ── 慢请求分级 ─────────────────────────────────────────────────────────
    _record_slow_request(method, normalized_path, duration)


def _record_slow_request(method: str, endpoint: str, duration: float) -> None:
    """检查并记录慢请求"""
    for severity, threshold in _slow_thresholds.items():
        if duration > threshold:
            SLOW_REQUESTS.labels(
                method=method,
                endpoint=endpoint,
                severity=severity,
            ).inc()


def record_cache_hit(cache_type: str = "memory") -> None:
    """记录缓存命中（Counter 增量）"""
    CACHE_HITS.labels(cache_type=cache_type).inc()


def record_cache_miss(cache_type: str = "memory") -> None:
    """记录缓存未命中（Counter 增量）"""
    CACHE_MISSES.labels(cache_type=cache_type).inc()


def record_db_query(
    operation: str,
    table: str,
    duration: float,
    error: Exception | None = None,
) -> None:
    """
    记录数据库查询性能

    Args:
        operation: 操作类型 (select/insert/update/delete)
        table: 表名
        duration: 查询耗时（秒）
        error: 异常对象（如果有）
    """
    DB_QUERY_DURATION_SECONDS.labels(
        operation=operation,
        table=table,
    ).observe(duration)

    if error:
        error_type = type(error).__name__
        DB_QUERY_ERRORS.labels(
            operation=operation,
            table=table,
            error_type=error_type,
        ).inc()


def record_external_api(
    provider: str,
    endpoint: str,
    duration: float,
    status_code: int | None = None,
    error: Exception | None = None,
) -> None:
    """
    记录外部 API 调用性能

    Args:
        provider: API 提供商 (openai/anthropic/firecrawl/...)
        endpoint: API 端点
        duration: 调用耗时（秒）
        status_code: HTTP 状态码（如果有）
        error: 异常对象（如果有）
    """
    EXTERNAL_API_DURATION_SECONDS.labels(
        provider=provider,
        endpoint=endpoint,
    ).observe(duration)

    if error or (status_code and status_code >= 400):
        error_code = str(status_code) if status_code else type(error).__name__
        EXTERNAL_API_ERRORS.labels(
            provider=provider,
            endpoint=endpoint,
            error_code=error_code or "unknown",
        ).inc()


# ══════════════════════════════════════════════════════════════════════════════
# ADR-041 三强制指标：记录入口
# ══════════════════════════════════════════════════════════════════════════════


def db_name_of(db_path: object) -> str:
    """把连接参数/路径归一成指标 label（只保留文件名，避免高基数标签）。"""
    try:
        return str(Path(str(db_path)).name) or "unknown"
    except Exception:  # pragma: no cover - 纯防御
        return "unknown"


def record_lock_wait(db_path: object) -> None:
    """记录一次 SQLite 锁等待（捕获到 OperationalError: database is locked）。"""
    DB_LOCK_WAIT_TOTAL.labels(db=db_name_of(db_path)).inc()


def record_conn_mode(*, mode: str, source: str, degraded: bool) -> None:
    """发布连接模型开关状态（D01：生效模式 / 来源 / 是否降级）。"""
    DB_CONN_MODE.labels(mode=mode, source=source).set(1)
    DB_CONN_MODE_DEGRADED.set(1 if degraded else 0)


def record_conn_mode_invalid(reason: str) -> None:
    """记录一次非法的 ``DB_CONN_MODE`` 取值（``reason`` 必须是枚举字面量）。"""
    DB_CONN_MODE_INVALID_TOTAL.labels(reason=reason).inc()


def record_process_role(*, role: str, source: str, invalid: bool) -> None:
    """发布进程角色状态（J01：生效角色 / 来源 / 是否非法回落）。"""
    PROCESS_ROLE.labels(role=role, source=source).set(1)
    if invalid:
        PROCESS_ROLE_INVALID_TOTAL.labels(reason="unknown_token").inc()


def record_slow_query(db_path: object, duration: float) -> None:
    """记录一条慢 SQL（超过 SLOW_QUERY_THRESHOLD_SECONDS）。"""
    if duration >= SLOW_QUERY_THRESHOLD_SECONDS:
        DB_SLOW_QUERY_TOTAL.labels(
            db=db_name_of(db_path),
            threshold=f">{int(SLOW_QUERY_THRESHOLD_SECONDS * 1000)}ms",
        ).inc()


def record_write_txn(db_path: object, duration: float) -> None:
    """记录一次写事务耗时。"""
    DB_WRITE_TXN_DURATION_SECONDS.labels(db=db_name_of(db_path)).observe(duration)


@contextmanager
def db_txn(db_path: object):
    """写事务计时 + 锁等待计数。

    用法::

        with db_txn("data/app/logs.db"):
            conn.execute(...)
            conn.commit()

    捕获 ``OperationalError: database is locked`` 后**重新抛出**（不吞异常），
    只是顺手把这次锁等待记进 ``sqlite_lock_wait_total``。
    """
    from sqlite3 import OperationalError

    started = time.perf_counter()
    try:
        yield
    except OperationalError as exc:
        if "locked" in str(exc).lower():
            record_lock_wait(db_path)
        raise
    finally:
        record_write_txn(db_path, time.perf_counter() - started)


def install_slow_query_trace(conn, db_path: object) -> None:
    """给 sqlite3 连接装上慢 SQL 计数（基于 set_trace_callback 的语句间隔计时）。

    开销：每条语句两次 Python 回调。只在**已收口的连接工厂**里使用，
    不要对全仓 304 处裸连接批量安装（那些连接走 AGENTS 的渐进收口路径）。
    """
    state = {"t": 0.0}

    def _trace(_stmt: str) -> None:
        now = time.perf_counter()
        if state["t"]:
            record_slow_query(db_path, now - state["t"])
        state["t"] = now

    try:
        conn.set_trace_callback(_trace)
    except Exception:  # pragma: no cover - 某些构建无此 API
        logger.debug("set_trace_callback 不可用，跳过慢 SQL 插桩")


def mark_sql_coverage(scope: str, ratio: float) -> None:
    """声明某个插桩范围的覆盖率，避免读数被误信（见 SQL_METRICS_COVERAGE 注释）。"""
    SQL_METRICS_COVERAGE.labels(scope=scope).set(ratio)


def record_router_import_failure(module: str, kind: str) -> None:
    """记录一次路由导入失败。kind: error（真异常）/ stale（模块已不存在）。"""
    ROUTER_IMPORT_FAILURES.labels(module=module, kind=kind).inc()


def assert_metrics_registered() -> list[str]:
    """ADR-041 的启动期断言：三强制指标必须已注册。返回缺失项（空列表 = 通过）。"""
    required = {
        "sqlite_lock_wait_total": DB_LOCK_WAIT_TOTAL,
        "sql_slow_query_total": DB_SLOW_QUERY_TOTAL,
        "db_write_txn_duration_seconds": DB_WRITE_TXN_DURATION_SECONDS,
    }
    missing = [name for name, metric in required.items() if metric is None]
    if missing:
        logger.error("[Metrics] 缺少 ADR-041 强制指标: %s", ", ".join(missing))
    return missing


def _normalize_path(path: str) -> str:
    """
    规范化路径，将动态参数替换为占位符

    Examples:
        /api/items/123  -> /api/items/{id}
        /api/users/abc  -> /api/users/{id}
    """
    import re

    # UUID 模式
    path = re.sub(
        r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
        "{id}",
        path,
        flags=re.IGNORECASE,
    )
    # 纯数字 ID 模式
    path = re.sub(r"/\d+(?=/|$)", "/{id}", path)
    # 其他可能的长数字
    path = re.sub(r"/\d{6,}(?=/|$)", "/{id}", path)

    return path


# ══════════════════════════════════════════════════════════════════════════════
# 中间件
# ══════════════════════════════════════════════════════════════════════════════


async def metrics_middleware(request: Request, call_next: Callable) -> Response:
    """
    Prometheus 指标中间件

    自动采集所有 HTTP 请求的指标，包含：
    - 请求计数、延迟、错误率
    - P50/P95/P99 延迟（通过 Summary）
    - 慢请求分级计数
    - 活跃请求数
    """
    # 跳过 /metrics 自身，避免递归
    if request.url.path == "/metrics":
        return await call_next(request)

    # 增加活跃请求计数
    ACTIVE_REQUESTS.inc()

    start_time = time.time()
    is_slow_in_flight = False
    slow_severity: str | None = None
    status_code = 500  # 默认值，防止 UnboundLocalError

    try:
        response = await call_next(request)
        status_code = response.status_code
    except Exception as _exc:
        logger.exception("Suppressed error in metrics")
        status_code = 500
        raise
    finally:
        duration = time.time() - start_time

        # 检查是否慢请求（并维护 in_flight 计数）
        for severity, threshold in _slow_thresholds.items():
            if duration > threshold and not is_slow_in_flight:
                SLOW_REQUESTS_IN_FLIGHT.labels(severity=severity).inc()
                is_slow_in_flight = True
                slow_severity = severity

        # 记录请求指标
        record_request(
            method=request.method,
            path=request.url.path,
            status_code=status_code,
            duration=duration,
        )

        ACTIVE_REQUESTS.dec()

        # 慢请求 in_flight 结束时减量
        if slow_severity:
            SLOW_REQUESTS_IN_FLIGHT.labels(severity=slow_severity).dec()

    return response


# ══════════════════════════════════════════════════════════════════════════════
# Metrics 端点处理
# ══════════════════════════════════════════════════════════════════════════════


def get_metrics() -> tuple[bytes, str]:
    """
    获取 Prometheus metrics 数据

    Returns:
        (metrics_bytes, content_type)
    """
    return generate_latest(), CONTENT_TYPE_LATEST
