"""RegimeService 单元测试"""


class TestRegimeService:
    def test_init(self):
        from backend.src.apps.backtest.infrastructure.regime_service import RegimeService

        svc = RegimeService()
        assert svc is not None
