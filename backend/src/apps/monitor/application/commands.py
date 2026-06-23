"""监控上下文 - CQRS 命令"""

from dataclasses import dataclass


@dataclass
class CreateAlertCommand:
    """创建告警命令"""

    name: str
    level: str
    message: str
    metric_name: str
    metric_value: float
    threshold: float
    strategy_id: int | None = None  # 关联的策略ID（可选）


@dataclass
class AcknowledgeAlertCommand:
    """确认告警命令"""

    alert_id: int


@dataclass
class ResolveAlertCommand:
    """解决告警命令"""

    alert_id: int


@dataclass
class RecordMetricCommand:
    """记录指标命令"""

    name: str
    value: float
    unit: str = ""
