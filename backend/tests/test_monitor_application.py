"""监控上下文 - Application层测试"""

from datetime import datetime

import pytest

from backend.src.apps.monitor.application.commands import (
    AcknowledgeAlertCommand,
    CreateAlertCommand,
    RecordMetricCommand,
    ResolveAlertCommand,
)
from backend.src.apps.monitor.application.queries import ListActiveAlertsQuery
from backend.src.apps.monitor.application.query_handlers import MonitorQueryHandler
from backend.src.apps.monitor.domain.entities import Alert, AlertLevel, AlertStatus
from backend.src.apps.monitor.infrastructure.repositories import SqliteAlertRepository, SqliteMetricRepository


@pytest.fixture(autouse=True)
def _clear_monitor_tables():
    """测试前清空 monitor_alerts / monitor_metrics 表，确保断言不受历史数据影响。"""
    import os
    import sqlite3
    from pathlib import Path

    from backend.src.apps.monitor.infrastructure.repositories import _ensure_monitor_alert_table
    from backend.src.shared.core.config import settings

    # 防呆（2026-11-11 实证）：确认连的是**本进程数据根**下的库。
    # 历史上 backend/tests/test_iam_field_perm.py 用仓储类属性去恢复全局单例
    # settings.DB_DIR，把它永久改到了 tmp_path/mktemp 目录 —— 那里没有
    # unified.db，sqlite 会静默建一个空库，于是这里 DELETE 撞
    # "no such table: monitor_alerts"。断言把这类污染**显式暴露**，
    # 而不是被下面的"按需建表"悄悄掩盖。
    data_root = os.environ.get("ART_DATA_DIR")
    if data_root:
        assert Path(settings.DB_DIR).resolve().is_relative_to(Path(data_root).resolve()), (
            f"settings.DB_DIR 被污染：{settings.DB_DIR} 不在本次进程数据根 {data_root} 下"
        )

    # monitor_alerts 由仓储模块在**导入期**建表（进程内仅一次）；monitor_metrics
    # 由 SqliteMetricRepository.save 按需创建。两者都不保证在"清表时刻"存在
    # —— 干净临时库里就没有，DB 路径一旦被改写更是彻底找不到。
    # 这里显式复用生产侧的按需建表入口（不重复 DDL：ADR-036 规定建表权归
    # migrations/），让本 fixture 不依赖任何导入顺序副作用。
    _ensure_monitor_alert_table()

    conn = sqlite3.connect(str(settings.DB_DIR / "unified.db"), timeout=30)
    try:
        # monitor_metrics 由 SqliteMetricRepository.save 按需创建，干净库中不存在，
        # 清空前需确保建表，否则 DELETE 报 no such table。
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS monitor_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                value REAL NOT NULL,
                unit TEXT NOT NULL DEFAULT '',
                timestamp TEXT NOT NULL
            )
            """
        )
        conn.execute("DELETE FROM monitor_alerts")
        conn.execute("DELETE FROM monitor_metrics")
        conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('monitor_alerts', 'monitor_metrics')")
        conn.commit()
    finally:
        conn.close()
    yield


class TestMonitorCommandHandlers:
    """MonitorCommandHandler 测试"""

    def test_handle_create_alert(self):
        """测试处理创建告警"""
        from backend.src.apps.monitor.application.command_handlers import MonitorCommandHandler

        alert_repo = SqliteAlertRepository()
        metric_repo = SqliteMetricRepository()
        handler = MonitorCommandHandler(alert_repo, metric_repo)

        command = CreateAlertCommand(
            name="Test Alert",
            level="warning",
            message="Test message",
            metric_name="cpu_usage",
            metric_value=85.0,
            threshold=80.0,
        )

        alert = handler.handle_create_alert(command)

        assert alert.name == "Test Alert"
        assert alert.level == AlertLevel.WARNING
        assert alert.message == "Test message"
        assert alert.metric_name == "cpu_usage"
        assert alert.metric_value == 85.0
        assert alert.threshold == 80.0
        # 85.0 > 80.0，所以告警应该被触发
        assert alert.status == AlertStatus.TRIGGERED

    def test_handle_acknowledge_alert(self):
        """测试处理确认告警"""
        from backend.src.apps.monitor.application.command_handlers import MonitorCommandHandler

        alert_repo = SqliteAlertRepository()
        metric_repo = SqliteMetricRepository()
        handler = MonitorCommandHandler(alert_repo, metric_repo)

        # 先创建告警（会被触发因为metric_value > threshold）
        alert = Alert(
            name="Test",
            level=AlertLevel.WARNING,
            message="Test",
        )
        alert_repo.save(alert)
        # 触发告警使其处于TRIGGERED状态
        alert.trigger()
        alert_repo.save(alert)

        command = AcknowledgeAlertCommand(alert_id=alert.id)
        result = handler.handle_acknowledge_alert(command)

        assert result is not None
        assert result.status == AlertStatus.ACKNOWLEDGED

    def test_handle_acknowledge_alert_not_found(self):
        """测试处理确认不存在的告警"""
        from backend.src.apps.monitor.application.command_handlers import MonitorCommandHandler

        alert_repo = SqliteAlertRepository()
        metric_repo = SqliteMetricRepository()
        handler = MonitorCommandHandler(alert_repo, metric_repo)

        command = AcknowledgeAlertCommand(alert_id=999)
        result = handler.handle_acknowledge_alert(command)

        assert result is None

    def test_handle_resolve_alert(self):
        """测试处理解决告警"""
        from backend.src.apps.monitor.application.command_handlers import MonitorCommandHandler

        alert_repo = SqliteAlertRepository()
        metric_repo = SqliteMetricRepository()
        handler = MonitorCommandHandler(alert_repo, metric_repo)

        # 先创建告警
        alert = Alert(
            name="Test",
            level=AlertLevel.ERROR,
            message="Test",
        )
        alert_repo.save(alert)

        command = ResolveAlertCommand(alert_id=alert.id)
        result = handler.handle_resolve_alert(command)

        assert result is not None
        assert result.status == AlertStatus.RESOLVED

    def test_handle_resolve_alert_not_found(self):
        """测试处理解决不存在的告警"""
        from backend.src.apps.monitor.application.command_handlers import MonitorCommandHandler

        alert_repo = SqliteAlertRepository()
        metric_repo = SqliteMetricRepository()
        handler = MonitorCommandHandler(alert_repo, metric_repo)

        command = ResolveAlertCommand(alert_id=999)
        result = handler.handle_resolve_alert(command)

        assert result is None

    def test_handle_record_metric(self):
        """测试处理记录指标"""
        from backend.src.apps.monitor.application.command_handlers import MonitorCommandHandler

        alert_repo = SqliteAlertRepository()
        metric_repo = SqliteMetricRepository()
        handler = MonitorCommandHandler(alert_repo, metric_repo)

        command = RecordMetricCommand(
            name="cpu_usage",
            value=75.5,
            unit="%",
        )

        metric = handler.handle_record_metric(command)

        assert metric.name == "cpu_usage"
        assert metric.value == 75.5
        assert metric.unit == "%"
        assert isinstance(metric.timestamp, datetime)


class TestMonitorQueryHandlers:
    """MonitorQueryHandler 测试"""

    def test_handle_list_active_alerts(self):
        """测试处理查询活跃告警"""
        alert_repo = SqliteAlertRepository()
        metric_repo = SqliteMetricRepository()

        # 创建多个告警
        for i, level in enumerate([AlertLevel.INFO, AlertLevel.WARNING, AlertLevel.ERROR]):
            alert = Alert(
                name=f"Alert {i}",
                level=level,
                message=f"Message {i}",
            )
            alert_repo.save(alert)

        from backend.src.apps.monitor.application.queries import ListActiveAlertsQuery

        handler = MonitorQueryHandler(alert_repo, metric_repo)
        query = ListActiveAlertsQuery()
        results = handler.handle_list_active_alerts(query)

        assert len(results) == 3

    def test_handle_list_active_alerts_filter_by_level(self):
        """测试按级别过滤告警"""
        alert_repo = SqliteAlertRepository()
        metric_repo = SqliteMetricRepository()

        # 创建不同级别的告警
        alert_repo.save(Alert(name="Info Alert", level=AlertLevel.INFO, message=""))
        alert_repo.save(Alert(name="Warning Alert", level=AlertLevel.WARNING, message=""))

        from backend.src.apps.monitor.application.queries import ListActiveAlertsQuery

        handler = MonitorQueryHandler(alert_repo, metric_repo)
        query = ListActiveAlertsQuery(level="warning")
        results = handler.handle_list_active_alerts(query)

        assert len(results) == 1
        assert results[0].level == AlertLevel.WARNING


class TestMonitorCommands:
    """Monitor 命令测试"""

    def test_create_alert_command_fields(self):
        """测试 CreateAlertCommand 字段"""
        command = CreateAlertCommand(
            name="Test",
            level="error",
            message="Error occurred",
            metric_name="error_count",
            metric_value=100.0,
            threshold=50.0,
        )

        assert command.name == "Test"
        assert command.level == "error"
        assert command.metric_value == 100.0

    def test_acknowledge_alert_command(self):
        """测试 AcknowledgeAlertCommand"""
        command = AcknowledgeAlertCommand(alert_id=123)
        assert command.alert_id == 123

    def test_resolve_alert_command(self):
        """测试 ResolveAlertCommand"""
        command = ResolveAlertCommand(alert_id=456)
        assert command.alert_id == 456

    def test_record_metric_command_defaults(self):
        """测试 RecordMetricCommand 默认值"""
        command = RecordMetricCommand(name="test", value=10.0)
        assert command.unit == ""  # 默认空字符串


class TestMonitorQueries:
    """Monitor 查询测试"""

    def test_list_active_alerts_query(self):
        """测试 ListActiveAlertsQuery"""

        query = ListActiveAlertsQuery()
        assert query.level is None

        query_with_level = ListActiveAlertsQuery(level="critical")
        assert query_with_level.level == "critical"
