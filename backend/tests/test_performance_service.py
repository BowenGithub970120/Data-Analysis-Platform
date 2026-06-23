"""PerformanceService 单元测试"""


class TestPerformanceService:
    def test_init(self):
        from backend.services.performance_service import PerformanceService

        svc = PerformanceService()
        assert svc is not None
