"""监控上下文 - 领域服务"""

from .entities import Alert, AlertLevel, Metric
from .repositories import AlertRepository, MetricRepository


class MonitorService:
    """监控服务"""

    def __init__(self, alert_repo: AlertRepository, metric_repo: MetricRepository):
        self._alert_repo = alert_repo
        self._metric_repo = metric_repo

    def check_threshold(
        self,
        metric_name: str,
        value: float,
        threshold: float,
        operator: str = ">",
    ) -> bool:
        """检查阈值"""
        ops = {
            ">": lambda v, t: v > t,
            ">=": lambda v, t: v >= t,
            "<": lambda v, t: v < t,
            "<=": lambda v, t: v <= t,
            "==": lambda v, t: v == t,
        }
        compare = ops.get(operator)
        return bool(compare(value, threshold)) if compare else False

    def create_alert(
        self,
        name: str,
        level: AlertLevel,
        message: str,
        metric_name: str,
        metric_value: float,
        threshold: float,
        strategy_id: int | None = None,
    ) -> Alert:
        """创建告警"""
        alert = Alert(
            name=name,
            level=level,
            message=message,
            metric_name=metric_name,
            metric_value=metric_value,
            threshold=threshold,
            strategy_id=strategy_id,
        )

        # 检查是否需要触发
        if self.check_threshold(metric_name, metric_value, threshold):
            alert.trigger()

        return self._alert_repo.save(alert)

    def get_active_alerts(self) -> list[Alert]:
        """获取活跃告警"""
        return self._alert_repo.list_active()

    def acknowledge_alert(self, alert: Alert) -> Alert:
        """确认告警"""
        alert.acknowledge()
        return self._alert_repo.save(alert)

    def resolve_alert(self, alert: Alert) -> Alert:
        """解决告警"""
        alert.resolve()
        return self._alert_repo.save(alert)

    def record_metric(self, name: str, value: float, unit: str = "") -> Metric:
        """记录指标"""
        metric = Metric(name=name, value=value, unit=unit)
        return self._metric_repo.save(metric)
