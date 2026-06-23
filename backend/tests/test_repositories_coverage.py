"""Repository 层单元测试 — 6 个缺少测试的 Repository"""


class TestDictRepository:
    def test_init(self):
        from backend.repositories.dict_repository import DictRepository

        repo = DictRepository()
        assert repo is not None


class TestAlertRepository:
    def test_init(self):
        from backend.repositories.alert_repository import AlertRepository

        repo = AlertRepository()
        assert repo is not None


class TestBreakEvenRepository:
    def test_init(self):
        from backend.repositories.break_even_repository import BreakEvenRepository

        repo = BreakEvenRepository()
        assert repo is not None


class TestLogsRepository:
    def test_init(self):
        from backend.repositories.logs_repository import LogsRepository

        repo = LogsRepository()
        assert repo is not None


class TestProfitRepository:
    def test_init(self):
        from backend.repositories.profit_repository import ProfitRepository

        repo = ProfitRepository()
        assert repo is not None


class TestStrategyRepository:
    def test_init(self):
        from backend.repositories.strategy_repository import StrategyRepository

        repo = StrategyRepository()
        assert repo is not None
