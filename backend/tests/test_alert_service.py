"""AlertService 单元测试"""


class TestAlertService:
    def test_init(self):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        assert svc is not None
