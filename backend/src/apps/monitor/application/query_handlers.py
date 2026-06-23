"""监控上下文 - 查询处理器"""

from ..domain.entities import Alert, AlertLevel
from ..domain.repositories import AlertRepository, MetricRepository
from ..domain.services import MonitorService
from .queries import GetAlertQuery, ListActiveAlertsQuery


class MonitorQueryHandler:
    """监控查询处理器"""

    def __init__(self, alert_repo: AlertRepository, metric_repo: MetricRepository):
        self._alert_repo = alert_repo
        self._metric_repo = metric_repo
        self._service = MonitorService(alert_repo, metric_repo)

    def handle_get_alert(self, query: GetAlertQuery) -> Alert | None:
        """处理获取告警"""
        return self._alert_repo.get_by_id(query.alert_id)

    def handle_list_active_alerts(self, query: ListActiveAlertsQuery) -> list[Alert]:
        """处理获取活跃告警列表"""
        if query.strategy_id:
            return self._alert_repo.list_by_strategy(query.strategy_id)
        if query.level:
            return self._alert_repo.list_by_level(AlertLevel(query.level))
        return self._service.get_active_alerts()
