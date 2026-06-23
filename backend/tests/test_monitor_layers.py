"""Monitor DDD 模块测试"""

from decimal import Decimal

import pytest

from backend.src.apps.monitor.domain.entities import (
    Alert,
    AlertLevel,
    AlertStatus,
    Metric,
)
from backend.src.apps.monitor.domain.repositories import AlertRepository, MetricRepository
from backend.src.apps.monitor.domain.value_objects import MetricValue, Threshold


# ===== Domain: Entities =====
class TestAlertEntity:
    def test_create_alert_defaults(self):
        alert = Alert(name="CPU告警", metric_name="cpu_usage", metric_value=85.0, threshold=80.0)
        assert alert.name == "CPU告警"
        assert alert.level == AlertLevel.INFO
        assert alert.status == AlertStatus.PENDING

    def test_alert_trigger(self):
        alert = Alert(name="测试")
        alert.trigger()
        assert alert.status == AlertStatus.TRIGGERED
        assert alert.triggered_at is not None

    def test_alert_acknowledge(self):
        alert = Alert(name="测试")
        alert.trigger()
        alert.acknowledge()
        assert alert.status == AlertStatus.ACKNOWLEDGED

    def test_alert_resolve(self):
        alert = Alert(name="测试")
        alert.resolve()
        assert alert.status == AlertStatus.RESOLVED

    def test_alert_acknowledge_only_from_triggered(self):
        alert = Alert(name="测试")
        alert.acknowledge()  # 非 TRIGGERED 状态，不应变化
        assert alert.status == AlertStatus.PENDING

    def test_alert_to_dict(self):
        alert = Alert(name="测试", metric_name="cpu", metric_value=85.0, threshold=80.0)
        d = alert.to_dict()
        assert d["name"] == "测试"
        assert "triggered_at" in d


class TestMetricEntity:
    def test_create_metric_defaults(self):
        metric = Metric(name="cpu_usage", value=85.0, unit="%")
        assert metric.name == "cpu_usage"
        assert metric.value == 85.0
        assert metric.unit == "%"

    def test_metric_to_dict(self):
        metric = Metric(name="mem", value=70.0, unit="%")
        d = metric.to_dict()
        assert d["name"] == "mem"
        assert d["value"] == 70.0


# ===== Domain: Value Objects =====
class TestThreshold:
    def test_create_threshold(self):
        t = Threshold.greater_than(80.0)
        assert t.value == 80.0
        assert t.operator == "gt"

    def test_threshold_matches_gt(self):
        t = Threshold.greater_than(80.0)
        assert t.matches(85.0) is True
        assert t.matches(75.0) is False

    def test_threshold_matches_lt(self):
        t = Threshold.less_than(80.0)
        assert t.matches(75.0) is True
        assert t.matches(85.0) is False

    def test_threshold_matches_gte(self):
        t = Threshold(Decimal("80"), "gte")
        assert t.matches(80.0) is True
        assert t.matches(85.0) is True
        assert t.matches(75.0) is False

    def test_threshold_matches_lte(self):
        t = Threshold(Decimal("80"), "lte")
        assert t.matches(80.0) is True
        assert t.matches(75.0) is True
        assert t.matches(85.0) is False

    def test_threshold_matches_eq(self):
        t = Threshold(Decimal("80"), "eq")
        assert t.matches(80.0) is True
        assert t.matches(80.000000001) is True  # 浮点容差
        assert t.matches(81.0) is False

    def test_threshold_matches_neq(self):
        t = Threshold(Decimal("80"), "neq")
        assert t.matches(81.0) is True
        assert t.matches(80.0) is False

    def test_threshold_invalid_operator(self):
        with pytest.raises(ValueError):
            Threshold(80.0, "invalid_op")

    def test_threshold_str(self):
        t = Threshold.greater_than(80.0)
        assert ">" in str(t)


class TestMetricValue:
    def test_create_metric_value(self):
        mv = MetricValue.from_float(85.0, "%")
        assert mv.to_float() == 85.0
        assert mv.unit == "%"

    def test_metric_value_str(self):
        mv = MetricValue.from_float(85.1234, "%")
        assert "85.12" in str(mv)

    def test_metric_value_equality(self):
        mv1 = MetricValue.from_float(85.0, "%")
        mv2 = MetricValue.from_float(85.0, "%")
        assert mv1 == mv2

    def test_metric_value_inequality_different_unit(self):
        mv1 = MetricValue.from_float(85.0, "%")
        mv2 = MetricValue.from_float(85.0, "MB")
        assert mv1 != mv2

    def test_metric_value_convert_unit(self):
        mv = MetricValue.from_float(1.5, "GB")
        mv_mb = mv.convert_unit("MB", 1024.0)
        assert abs(mv_mb.to_float() - 1536.0) < 0.1
        assert mv_mb.unit == "MB"

    def test_metric_value_comparison(self):
        mv1 = MetricValue.from_float(80.0, "%")
        mv2 = MetricValue.from_float(90.0, "%")
        assert mv1 < mv2


# ===== Domain: Repository Interfaces =====
class TestAlertRepositoryInterface:
    def test_interface_has_required_methods(self):
        assert hasattr(AlertRepository, "save")
        assert hasattr(AlertRepository, "get_by_id")
        assert hasattr(AlertRepository, "list_active")


class TestMetricRepositoryInterface:
    def test_interface_has_required_methods(self):
        assert hasattr(MetricRepository, "save")
        assert hasattr(MetricRepository, "list_by_name")
