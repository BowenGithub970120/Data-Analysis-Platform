"""监控上下文 - 命令处理器"""

from ..domain.entities import Alert, AlertLevel, Metric
from ..domain.repositories import AlertRepository, MetricRepository
from ..domain.services import MonitorService
from .commands import (
    AcknowledgeAlertCommand,
    CreateAlertCommand,
    RecordMetricCommand,
    ResolveAlertCommand,
)


class MonitorCommandHandler:
    """监控命令处理器"""

    def __init__(self, alert_repo: AlertRepository, metric_repo: MetricRepository):
        self._alert_repo = alert_repo
        self._metric_repo = metric_repo
        self._service = MonitorService(alert_repo, metric_repo)

    def handle_create_alert(self, command: CreateAlertCommand) -> Alert:
        """处理创建告警"""
        return self._service.create_alert(
            name=command.name,
            level=AlertLevel(command.level),
            message=command.message,
            metric_name=command.metric_name,
            metric_value=command.metric_value,
            threshold=command.threshold,
            strategy_id=command.strategy_id,
        )

    def handle_acknowledge_alert(self, command: AcknowledgeAlertCommand) -> Alert | None:
        """处理确认告警"""
        alert = self._alert_repo.get_by_id(command.alert_id)
        if alert is None:
            return None
        return self._service.acknowledge_alert(alert)

    def handle_resolve_alert(self, command: ResolveAlertCommand) -> Alert | None:
        """处理解决告警"""
        alert = self._alert_repo.get_by_id(command.alert_id)
        if alert is None:
            return None
        return self._service.resolve_alert(alert)

    def handle_record_metric(self, command: RecordMetricCommand) -> Metric:
        """处理记录指标"""
        return self._service.record_metric(
            name=command.name,
            value=command.value,
            unit=command.unit,
        )
