"""FactorService 单元测试"""


class TestFactorService:
    def test_init(self):
        from backend.src.apps.strategies.infrastructure.factor_service import FactorService

        svc = FactorService()
        assert svc is not None
