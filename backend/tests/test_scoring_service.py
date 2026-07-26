"""ScoringService 单元测试"""


class TestScoringService:
    def test_init(self):
        from backend.src.apps.backtest.infrastructure.scoring_service import ScoringService

        svc = ScoringService()
        assert svc is not None
