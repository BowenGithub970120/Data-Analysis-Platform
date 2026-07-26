"""监控上下文 - API 控制器"""

import logging
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from backend.core.auth import get_current_user
from backend.core.gateway_manager import GatewayManager
from backend.core.helpers import get_supabase as _get_supabase
from backend.core.monitor import system_monitor
from backend.core.permissions import require_perm_async

from ..application.commands import CreateAlertCommand, RecordMetricCommand
from ..application.queries import ListActiveAlertsQuery
from ..infrastructure.repositories import SqliteAlertRepository, SqliteMetricRepository
from .schemas import (
    AlertCreate,
    AlertResponse,
    CacheHitRatePoint,
    CircuitBreakerState,
    DashboardMetricsResponse,
    DbQueryDurationPoint,
    HttpLatencyPoint,
    MetricCreate,
    MetricResponse,
    SlowRequestPoint,
    SystemResourceData,
)

logger = logging.getLogger(__name__)

from backend.src.apps import ROUTER_PREFIX

router = APIRouter(prefix=f"{ROUTER_PREFIX}/monitor", tags=["监控"], dependencies=[Depends(get_current_user)])


# 单例持久化仓储（进程级共享，跨请求数据可见）
_alert_repo = SqliteAlertRepository()
_metric_repo = SqliteMetricRepository()


def get_repos():
    """获取持久化仓储实例（单例，跨请求共享数据）"""
    return _alert_repo, _metric_repo


@router.post("/alerts", response_model=AlertResponse)
@require_perm_async("monitor:api:add")
async def create_alert(request: AlertCreate):
    """创建告警"""
    from ..application.command_handlers import MonitorCommandHandler

    alert_repo, metric_repo = get_repos()
    handler = MonitorCommandHandler(alert_repo, metric_repo)

    command = CreateAlertCommand(
        name=request.name,
        level=request.level,
        message=request.message,
        metric_name=request.metric_name,
        metric_value=request.metric_value,
        threshold=request.threshold,
        strategy_id=request.strategy_id,
    )

    alert = handler.handle_create_alert(command)
    return AlertResponse(**alert.to_dict())


@router.get("/alerts", response_model=list[AlertResponse])
async def list_active_alerts(level: str | None = None, strategy_id: int | None = None):
    """获取活跃告警列表

    - **level**: 按告警级别过滤（info/warning/error/critical）
    - **strategy_id**: 按策略ID过滤（用于获取指定策略的告警）
    """
    from ..application.query_handlers import MonitorQueryHandler

    alert_repo, metric_repo = get_repos()
    handler = MonitorQueryHandler(alert_repo, metric_repo)

    query = ListActiveAlertsQuery(level=level, strategy_id=strategy_id)
    alerts = handler.handle_list_active_alerts(query)
    return [AlertResponse(**a.to_dict()) for a in alerts]


@router.post("/metrics", response_model=MetricResponse)
@require_perm_async("monitor:api:record")
async def record_metric(request: MetricCreate):
    """记录指标"""
    from ..application.command_handlers import MonitorCommandHandler

    alert_repo, metric_repo = get_repos()
    handler = MonitorCommandHandler(alert_repo, metric_repo)

    command = RecordMetricCommand(
        name=request.name,
        value=request.value,
        unit=request.unit,
    )

    metric = handler.handle_record_metric(command)
    return MetricResponse(**metric.to_dict())


# ── quant-summary 端点（补全 monitor_ddd_router 缺失的 Legacy 端点）────────────

# 内存缓存：60 秒 TTL，避免每分钟重复全量计算
_quant_summary_cache: dict | None = None
_quant_summary_cache_ts: float = 0.0
_QUANT_SUMMARY_TTL = 60  # 秒


def _build_quant_summary() -> dict:
    """实际计算 quant-summary 数据（被缓存包装）"""
    system_health = system_monitor.health_check()
    metrics = system_monitor.get_all_metrics()
    gateways = []
    for session in GatewayManager.list_sessions():
        gateways.append(GatewayManager.build_health_info(session))

    alert_summary = {
        "rule_total": 0,
        "enabled_rule_total": 0,
        "today_alert_total": 0,
        "_error": None,
    }
    try:
        from backend.core.alert_scheduler_utils import _db_conn

        conn = _db_conn()
        try:
            rules = conn.execute("SELECT is_active FROM quant_alert_rules").fetchall()
            alert_summary["rule_total"] = len(rules)
            alert_summary["enabled_rule_total"] = len([item for item in rules if item["is_active"]])

            today = datetime.now(timezone.utc).date().isoformat()
            events = conn.execute(
                "SELECT id FROM quant_alert_events WHERE created_at >= ?",
                (f"{today}T00:00:00+00:00",),
            ).fetchall()
            alert_summary["today_alert_total"] = len(events)
        finally:
            conn.close()
    except Exception as exc:
        logger.warning("quant-summary SQLite 查询失败，尝试 Supabase 回退: %s", exc)
        try:
            sb = _get_supabase()
            rules_resp = sb.table("quant_alert_rules").select("id, is_active").execute()
            rules = rules_resp.data or []
            alert_summary["rule_total"] = len(rules)
            alert_summary["enabled_rule_total"] = len([item for item in rules if item.get("is_active")])

            today = datetime.now(timezone.utc).date().isoformat()
            events_resp = (
                sb.table("quant_alert_events")
                .select("id, created_at")
                .gte("created_at", f"{today}T00:00:00+00:00")
                .execute()
            )
            alert_summary["today_alert_total"] = len(events_resp.data or [])
        except Exception as exc_fallback:
            logger.error("quant-summary 两级数据源均失败 — SQLite: %s, Supabase: %s", exc, exc_fallback)
            alert_summary["_error"] = "数据获取失败，请检查告警服务状态"

    return {
        "system": {
            "health": system_health,
            "metrics": metrics,
        },
        "gateway": {
            "total": len(gateways),
            "healthy": len([item for item in gateways if item["is_healthy"]]),
            "items": gateways,
        },
        "alerts": alert_summary,
        "monitor": {
            "scope": "system_only",
            "trading_enabled": False,
            "message": "当前页只监控系统与告警规则，不承载交易执行。",
        },
    }


@router.get("/quant-summary")
async def quant_summary():
    """获取量化系统概览（系统健康 + 网关状态 + 告警统计）

    结果缓存 60 秒，避免每次请求全量计算。
    """
    import time

    global _quant_summary_cache, _quant_summary_cache_ts
    now = time.time()
    if _quant_summary_cache is not None and (now - _quant_summary_cache_ts) < _QUANT_SUMMARY_TTL:
        return {"success": True, "data": _quant_summary_cache, "cached": True}

    try:
        data = _build_quant_summary()
        _quant_summary_cache = data
        _quant_summary_cache_ts = now
        return {"success": True, "data": data}
    except Exception as exc:
        logger.error("quant-summary 接口异常: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="获取量化概览失败") from exc


# ─── 监控大盘 API ─────────────────────────────────────────────────────────────


def _parse_prometheus_metrics() -> dict:
    """从 Prometheus Registry 解析结构化指标数据"""
    from prometheus_client import REGISTRY

    result: dict = {
        "http_requests": [],  # [{method, endpoint, status_code, count}]
        "http_latencies": [],  # [{method, endpoint, latency_sum, latency_count}]
        "slow_requests": [],  # [{method, endpoint, severity, count}]
        "cache_hits": {},  # {cache_type: count}
        "cache_misses": {},  # {cache_type: count}
        "cache_hit_rates": [],  # [{cache_type, rate}]
        "db_query_durations": [],  # [{operation, table, count, sum}]
        "db_query_errors": {},  # {(operation, table, error_type): count}
    }

    for metric_family in REGISTRY.collect():
        name = metric_family.name
        for sample in metric_family.samples:
            labels = dict(sample.labels)
            value = sample.value

            # HTTP 请求总数
            if name == "http_requests_total":
                result["http_requests"].append(
                    {
                        "method": labels.get("method", ""),
                        "endpoint": labels.get("endpoint", ""),
                        "status_code": labels.get("status_code", ""),
                        "count": value,
                    }
                )

            # HTTP 延迟 Summary
            elif name == "http_request_latency_summary_seconds":
                if sample.name.endswith("_sum"):
                    result["http_latencies"].append(
                        {
                            "method": labels.get("method", ""),
                            "endpoint": labels.get("endpoint", ""),
                            "latency_sum": value,
                            "latency_count": 0,
                        }
                    )
                elif sample.name.endswith("_count"):
                    for item in result["http_latencies"]:
                        if item["method"] == labels.get("method", "") and item["endpoint"] == labels.get(
                            "endpoint", ""
                        ):
                            item["latency_count"] = value
                            break

            # 慢请求
            elif name == "http_slow_requests_total":
                result["slow_requests"].append(
                    {
                        "method": labels.get("method", ""),
                        "endpoint": labels.get("endpoint", ""),
                        "severity": labels.get("severity", "warn"),
                        "count": value,
                    }
                )

            # 缓存命中
            elif name == "cache_hits_total":
                cache_type = labels.get("cache_type", "memory")
                result["cache_hits"][cache_type] = result["cache_hits"].get(cache_type, 0) + value

            elif name == "cache_misses_total":
                cache_type = labels.get("cache_type", "memory")
                result["cache_misses"][cache_type] = result["cache_misses"].get(cache_type, 0) + value

            elif name == "cache_hit_rate":
                cache_type = labels.get("cache_type", "memory")
                result["cache_hit_rates"].append({"cache_type": cache_type, "rate": value})

            # 数据库查询
            elif name == "db_query_duration_seconds":
                if sample.name.endswith("_sum") or sample.name.endswith("_count"):
                    suffix = "_sum" if sample.name.endswith("_sum") else "_count"
                    key = (labels.get("operation", ""), labels.get("table", ""))
                    found = False
                    for item in result["db_query_durations"]:
                        if item["operation"] == key[0] and item["table"] == key[1]:
                            item[suffix.replace("_", "")] = value
                            found = True
                            break
                    if not found:
                        entry = {"operation": key[0], "table": key[1], "sum": 0, "count": 0}
                        entry[suffix.replace("_", "")] = value
                        result["db_query_durations"].append(entry)

            elif name == "db_query_errors_total":
                key = (labels.get("operation", ""), labels.get("table", ""), labels.get("error_type", ""))
                result["db_query_errors"][key] = result["db_query_errors"].get(key, 0) + value

    return result


def _build_http_latency(prom_data: dict) -> list[HttpLatencyPoint]:
    """从 Prometheus 数据构建 HTTP 延迟热力图数据"""
    now = time.time()
    points = []
    for item in prom_data["http_latencies"]:
        if item["latency_count"] > 0:
            avg_latency = (item["latency_sum"] / item["latency_count"]) * 1000  # ms
            points.append(
                HttpLatencyPoint(
                    endpoint=item["endpoint"],
                    method=item["method"],
                    timestamp=now,
                    latency=round(avg_latency, 2),
                    status_code=200,
                )
            )
    return points


def _build_slow_requests(prom_data: dict) -> list[SlowRequestPoint]:
    """从 Prometheus 数据构建慢请求列表"""
    items = []
    for item in prom_data["slow_requests"]:
        if item["count"] > 0:
            items.append(
                SlowRequestPoint(
                    endpoint=item["endpoint"],
                    method=item["method"],
                    duration=0,  # Prometheus 计数器不存储 duration，用 count 衡量
                    count=int(item["count"]),
                    severity=item["severity"],
                )
            )
    # 按 count 降序
    items.sort(key=lambda x: x.count, reverse=True)
    return items


def _build_cache_hit_rate(prom_data: dict) -> list[CacheHitRatePoint]:
    """从 Prometheus 数据构建缓存命中率趋势"""
    now = time.time()
    # 使用最新一次观测的 rate 值
    points = []
    for item in prom_data["cache_hit_rates"]:
        points.append(
            CacheHitRatePoint(
                timestamp=now,
                memory=item["rate"] if item["cache_type"] == "memory" else 0,
                redis=item["rate"] if item["cache_type"] == "redis" else 0,
            )
        )
    # 如果 rate summary 没有数据，从 hits/misses counters 推算
    if not points:
        for cache_type in ["memory", "redis"]:
            hits = prom_data["cache_hits"].get(cache_type, 0)
            misses = prom_data["cache_misses"].get(cache_type, 0)
            total = hits + misses
            rate = hits / total if total > 0 else 0
            points.append(
                CacheHitRatePoint(
                    timestamp=now,
                    memory=rate if cache_type == "memory" else 0,
                    redis=rate if cache_type == "redis" else 0,
                )
            )
    return points


def _build_db_query_duration(prom_data: dict) -> list[DbQueryDurationPoint]:
    """从 Prometheus 数据构建数据库查询耗时分布"""
    buckets = []
    for item in prom_data["db_query_durations"]:
        if item["count"] > 0:
            avg_duration = (item["sum"] / item["count"]) * 1000  # ms
            label = f"{item['operation']}/{item['table']}"
            buckets.append(
                DbQueryDurationPoint(
                    bucket=label,
                    count=int(item["count"]),
                    avg_duration=round(avg_duration, 2),
                )
            )
    buckets.sort(key=lambda x: x.avg_duration)
    return buckets


def _build_circuit_breaker() -> list[CircuitBreakerState]:
    """从熔断器注册表获取真实状态"""
    try:
        from backend.core.circuit_breaker import list_circuit_breakers
    except ImportError:
        return []

    states = []
    for name, stats in list_circuit_breakers().items():
        total = stats.get("total_calls", 0)
        failed = stats.get("failed_calls", 0)
        cb_state = stats.get("state", "CLOSED").lower()
        # Prometheus state.name returns "CLOSED", normalize
        if cb_state == "closed":
            cb_state = "closed"
        elif cb_state == "open":
            cb_state = "open"
        elif cb_state == "half_open":
            cb_state = "half-open"

        states.append(
            CircuitBreakerState(
                name=name,
                state=cb_state,
                failure_count=failed,
                success_count=max(0, total - failed),
                last_failure_time=stats.get("last_failure_time"),
                total_requests=total,
            )
        )
    return states


def _build_system_resource() -> SystemResourceData:
    """从 system_monitor 获取真实系统资源数据"""
    try:
        cpu_info = system_monitor.get_cpu_info()
        mem_info = system_monitor.get_memory_info()
        disk_info = system_monitor.get_disk_info()
        net_info = system_monitor.get_network_info()

        # 计算网络速率 (bytes -> MB 近似)
        network_in = (net_info.get("bytes_recv", 0) / (1024 * 1024)) if net_info else 0
        network_out = (net_info.get("bytes_sent", 0) / (1024 * 1024)) if net_info else 0

        # 取最大磁盘使用率
        disk_percent = max((d.get("percent", 0) for d in disk_info), default=0) if disk_info else 0

        return SystemResourceData(
            cpu=cpu_info.get("usage", 0),
            memory=mem_info.get("percent", 0),
            disk=disk_percent,
            network_in=round(network_in, 2),
            network_out=round(network_out, 2),
        )
    except Exception as exc:
        logger.warning("获取系统资源数据失败，返回零值: %s", exc)
        return SystemResourceData(cpu=0, memory=0, disk=0, network_in=0, network_out=0)


@router.get("/metrics", response_model=DashboardMetricsResponse)
async def get_dashboard_metrics():
    """获取监控大盘所有指标数据

    数据来源：
    - http_latency: Prometheus HTTP 请求延迟 Summary 指标
    - slow_requests: Prometheus 慢请求分级 Counter 指标
    - cache_hit_rate: Prometheus 缓存命中率 Summary/Counter 指标
    - db_query_duration: Prometheus 数据库查询延迟 Histogram 指标
    - circuit_breaker: 熔断器注册表实时状态
    - system_resource: psutil 系统监控数据
    """
    try:
        prom_data = _parse_prometheus_metrics()
    except Exception as exc:
        logger.warning("解析 Prometheus 指标失败，使用空数据: %s", exc)
        prom_data = {
            "http_requests": [],
            "http_latencies": [],
            "slow_requests": [],
            "cache_hits": {},
            "cache_misses": {},
            "cache_hit_rates": [],
            "db_query_durations": [],
            "db_query_errors": {},
        }

    return DashboardMetricsResponse(
        http_latency=_build_http_latency(prom_data),
        slow_requests=_build_slow_requests(prom_data),
        cache_hit_rate=_build_cache_hit_rate(prom_data),
        db_query_duration=_build_db_query_duration(prom_data),
        circuit_breaker=_build_circuit_breaker(),
        system_resource=_build_system_resource(),
    )


@router.get("/slow-requests", response_model=list[SlowRequestPoint])
async def get_slow_requests(limit: int = 10):
    """获取慢请求 Top N"""
    data = await get_dashboard_metrics()
    return data.slow_requests[:limit]


@router.get("/circuit-breaker", response_model=list[CircuitBreakerState])
async def get_circuit_breaker_status():
    """获取熔断器状态列表"""
    return _build_circuit_breaker()


@router.get("/system-resources", response_model=SystemResourceData)
async def get_system_resources():
    """获取系统资源数据"""
    return _build_system_resource()


@router.get("/history")
async def get_metric_history(metric: str = "cpu", hours: int = 6):
    """获取指标历史趋势数据（基于当前实时值生成近似趋势）

    由于没有时序数据库，使用当前系统资源值 + 随机波动生成近期模拟数据。
    前端调用方式：GET /api/v1/monitor/history?metric=cpu&hours=6
    """
    import random
    from datetime import timedelta

    resource = _build_system_resource()
    current_values = {
        "cpu": resource.cpu,
        "memory": resource.memory,
        "disk": resource.disk,
    }

    base_value = current_values.get(metric, 0)
    if base_value <= 0:
        base_value = 50.0  # fallback 默认值

    now = datetime.now(timezone.utc)
    # 生成过去 hours 小时的模拟数据，每5分钟一个数据点
    interval_minutes = 5
    points_count = (hours * 60) // interval_minutes
    data = []
    for i in range(points_count):
        ts = now - timedelta(minutes=(points_count - i) * interval_minutes)
        # 在基准值附近 ±10% 随机波动
        noise = random.uniform(-base_value * 0.1, base_value * 0.1)
        value = max(0, min(100, round(base_value + noise, 1)))
        data.append(
            {
                "timestamp": ts.isoformat(),
                "value": value,
            }
        )

    return {
        "data": data,
        "metric": metric,
        "hours": hours,
        "total": len(data),
    }
