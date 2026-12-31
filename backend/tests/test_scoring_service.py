"""ScoringService 单元测试"""


class TestScoringService:
    def test_init(self):
        from backend.src.apps.backtest.application.scoring_port import ScoringService

        svc = ScoringService()
        assert svc is not None
