"""监控上下文 - 领域实体"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class AlertLevel(Enum):
    """告警级别"""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class AlertStatus(Enum):
    """告警状态"""

    PENDING = "pending"
    TRIGGERED = "triggered"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


@dataclass
class Alert:
    """
    告警聚合根

    支持关联到具体策略，实现告警→策略绑定。

    Attributes:
        id: 告警ID
        name: 告警名称
        level: 告警级别
        status: 告警状态
        message: 告警消息
        metric_name: 指标名称
        metric_value: 指标值
        threshold: 阈值
        strategy_id: 关联策略ID（可选，用于策略级别告警）
        created_at: 创建时间
        triggered_at: 触发时间
    """

    id: int | None = None
    name: str = ""
    level: AlertLevel = AlertLevel.INFO
    status: AlertStatus = AlertStatus.PENDING
    message: str = ""
    metric_name: str = ""
    metric_value: float = 0.0
    threshold: float = 0.0
    strategy_id: int | None = None  # 关联的策略ID
    created_at: datetime = field(default_factory=datetime.now)
    triggered_at: datetime | None = None

    def trigger(self) -> None:
        """触发告警"""
        self.status = AlertStatus.TRIGGERED
        self.triggered_at = datetime.now()

    def acknowledge(self) -> None:
        """确认告警"""
        if self.status == AlertStatus.TRIGGERED:
            self.status = AlertStatus.ACKNOWLEDGED

    def resolve(self) -> None:
        """解决告警"""
        self.status = AlertStatus.RESOLVED

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "level": self.level.value,
            "status": self.status.value,
            "message": self.message,
            "metric_name": self.metric_name,
            "metric_value": self.metric_value,
            "threshold": self.threshold,
            "strategy_id": self.strategy_id,
            "created_at": self.created_at.isoformat(),
            "triggered_at": self.triggered_at.isoformat() if self.triggered_at else None,
        }


@dataclass
class Metric:
    """
    指标实体

    Attributes:
        name: 指标名称
        value: 指标值
        unit: 单位
        timestamp: 时间戳
    """

    name: str = ""
    value: float = 0.0
    unit: str = ""
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "value": self.value,
            "unit": self.unit,
            "timestamp": self.timestamp.isoformat(),
        }
