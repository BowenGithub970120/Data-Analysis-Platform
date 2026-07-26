"""NotificationService 单元测试"""

from backend.src.apps.monitor.infrastructure.notification_service import NotificationService


class TestNotificationService:
    def test_init(self):
        svc = NotificationService()
        assert svc is not None

    def test_has_methods(self):
        svc = NotificationService()
        # Check whatever public methods exist
        public_methods = [m for m in dir(svc) if not m.startswith("_") and callable(getattr(svc, m))]
        assert len(public_methods) > 0
