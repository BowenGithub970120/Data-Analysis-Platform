"""PerformanceService 单元测试"""


class TestPerformanceService:
    def test_init(self):
        from backend.src.apps.backtest.infrastructure.performance_service import PerformanceService

        svc = PerformanceService()
        assert svc is not None
