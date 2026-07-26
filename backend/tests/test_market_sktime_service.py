"""MarketSktimeService 单元测试"""


class TestMarketSktimeService:
    def test_init(self):
        from backend.src.apps.market_data.infrastructure.market_sktime_service import MarketSktimeService

        svc = MarketSktimeService()
        assert svc is not None
