"""监控上下文

管理系统监控、告警和指标。

Example:
    >>> from backend.src.apps.monitor import MonitorService
    >>> from backend.src.apps.monitor.infrastructure.repositories import SqliteAlertRepository
    >>> alert_repo = SqliteAlertRepository()
"""

from .api import router
from .application import (
    AcknowledgeAlertCommand,
    CreateAlertCommand,
    GetAlertQuery,
    ListActiveAlertsQuery,
    MonitorCommandHandler,
    MonitorQueryHandler,
    RecordMetricCommand,
    ResolveAlertCommand,
)
from .domain import (
    Alert,
    AlertLevel,
    AlertRepository,
    AlertStatus,
    Metric,
    MetricRepository,
    MonitorService,
)
from .infrastructure import (
    SqliteAlertRepository,
    SqliteMetricRepository,
)

__all__ = [
    # Domain
    "Alert",
    "Metric",
    "AlertLevel",
    "AlertStatus",
    "AlertRepository",
    "MetricRepository",
    "MonitorService",
    # Application
    "CreateAlertCommand",
    "AcknowledgeAlertCommand",
    "ResolveAlertCommand",
    "RecordMetricCommand",
    "GetAlertQuery",
    "ListActiveAlertsQuery",
    "MonitorCommandHandler",
    "MonitorQueryHandler",
    # Infrastructure
    "SqliteAlertRepository",
    "SqliteMetricRepository",
    # API
    "router",
]
