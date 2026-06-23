"""监控上下文 - API schemas"""

from datetime import datetime

from pydantic import BaseModel, Field


class AlertCreate(BaseModel):
    """创建告警请求"""

    name: str = Field(..., description="告警名称")
    level: str = Field(default="info", description="告警级别: info/warning/error/critical")
    message: str = Field(default="", description="告警消息")
    metric_name: str = Field(default="", description="指标名称")
    metric_value: float = Field(default=0, description="指标值")
    threshold: float = Field(default=0, description="阈值")
    strategy_id: int | None = Field(default=None, description="关联的策略ID（可选）")


class AlertResponse(BaseModel):
    """告警响应"""

    id: int | None = None
    name: str
    level: str
    status: str
    message: str
    metric_name: str
    metric_value: float
    threshold: float
    strategy_id: int | None = None
    created_at: datetime
    triggered_at: datetime | None = None


class MetricCreate(BaseModel):
    """创建指标请求"""

    name: str = Field(..., description="指标名称")
    value: float = Field(..., description="指标值")
    unit: str = Field(default="", description="单位")


class MetricResponse(BaseModel):
    """指标响应"""

    name: str
    value: float
    unit: str
    timestamp: datetime


# ─── Dashboard Schemas ────────────────────────────────────────────────────────


class HttpLatencyPoint(BaseModel):
    """HTTP 延迟数据点"""

    endpoint: str
    method: str
    timestamp: float
    latency: float
    status_code: int


class SlowRequestPoint(BaseModel):
    """慢请求数据"""

    endpoint: str
    method: str
    duration: float
    count: int
    severity: str


class CacheHitRatePoint(BaseModel):
    """缓存命中率数据"""

    timestamp: float
    memory: float
    redis: float


class DbQueryDurationPoint(BaseModel):
    """数据库查询耗时分布"""

    bucket: str
    count: int
    avg_duration: float


class CircuitBreakerState(BaseModel):
    """熔断器状态"""

    name: str
    state: str  # closed, open, half-open
    failure_count: int
    success_count: int
    last_failure_time: float | None = None
    total_requests: int


class SystemResourceData(BaseModel):
    """系统资源数据"""

    cpu: float
    memory: float
    disk: float
    network_in: float
    network_out: float


class DashboardMetricsResponse(BaseModel):
    """监控大盘数据响应"""

    http_latency: list[HttpLatencyPoint]
    slow_requests: list[SlowRequestPoint]
    cache_hit_rate: list[CacheHitRatePoint]
    db_query_duration: list[DbQueryDurationPoint]
    circuit_breaker: list[CircuitBreakerState]
    system_resource: SystemResourceData
