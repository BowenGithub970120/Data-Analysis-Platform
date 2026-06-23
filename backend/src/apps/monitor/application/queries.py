"""监控上下文 - CQRS 查询"""

from dataclasses import dataclass


@dataclass
class GetAlertQuery:
    """获取告警查询"""

    alert_id: int


@dataclass
class ListActiveAlertsQuery:
    """获取活跃告警列表查询"""

    level: str | None = None
    strategy_id: int | None = None  # 按策略ID过滤（可选）


@dataclass
class RecordMetricQuery:
    """记录指标查询"""

    name: str
    value: float
    unit: str = ""
