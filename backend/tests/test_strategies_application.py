"""
策略研究上下文 - commands / queries dataclass 测试
"""

import sys
from pathlib import Path

# 将 backend/src 加入 sys.path，使 import apps.xxx 可用
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


from apps.strategies.application.commands import (
    ActivateStrategyCommand,
    ArchiveStrategyCommand,
    CreateStrategyCommand,
    PauseStrategyCommand,
    RunBacktestCommand,
    UpdateStrategyCommand,
)
from apps.strategies.application.queries import (
    GetStrategyBacktestsQuery,
    GetStrategyQuery,
    GetStrategySignalsQuery,
    ListStrategiesQuery,
    SearchStrategiesQuery,
)

# ─────────────────────────────────────────────
#  CreateStrategyCommand
# ─────────────────────────────────────────────


class TestCreateStrategyCommand:
    def test_minimal(self):
        cmd = CreateStrategyCommand(name="S", code="def run(): pass", strategy_type="stock")
        assert cmd.name == "S"
        assert cmd.code == "def run(): pass"
        assert cmd.strategy_type == "stock"  # default
        assert cmd.market_type == "stock"  # default
        assert cmd.parameters is None
        assert cmd.created_by is None

    def test_full(self):
        cmd = CreateStrategyCommand(
            name="均线策略",
            code="def alpha(): pass",
            strategy_type="mean_reversion",
            market_type="crypto",
            parameters={"window": 20},
            created_by=42,
        )
        assert cmd.strategy_type == "mean_reversion"
        assert cmd.market_type == "crypto"
        assert cmd.parameters == {"window": 20}
        assert cmd.created_by == 42

    def test_is_dataclass(self):
        from dataclasses import is_dataclass

        assert is_dataclass(CreateStrategyCommand)


# ─────────────────────────────────────────────
#  UpdateStrategyCommand
# ─────────────────────────────────────────────


class TestUpdateStrategyCommand:
    def test_minimal(self):
        cmd = UpdateStrategyCommand(strategy_id=1)
        assert cmd.strategy_id == 1
        assert cmd.name is None
        assert cmd.code is None
        assert cmd.parameters is None

    def test_partial_update(self):
        cmd = UpdateStrategyCommand(strategy_id=5, name="新名字", code=None)
        assert cmd.name == "新名字"
        assert cmd.code is None


# ─────────────────────────────────────────────
#  Activate / Pause / Archive
# ─────────────────────────────────────────────


class TestActivateStrategyCommand:
    def test_create(self):
        cmd = ActivateStrategyCommand(strategy_id=7)
        assert cmd.strategy_id == 7


class TestPauseStrategyCommand:
    def test_create_with_reason(self):
        cmd = PauseStrategyCommand(strategy_id=3, reason="市场异常")
        assert cmd.reason == "市场异常"

    def test_create_without_reason(self):
        cmd = PauseStrategyCommand(strategy_id=3)
        assert cmd.reason is None


class TestArchiveStrategyCommand:
    def test_create(self):
        cmd = ArchiveStrategyCommand(strategy_id=99)
        assert cmd.strategy_id == 99


# ─────────────────────────────────────────────
#  RunBacktestCommand
# ─────────────────────────────────────────────


class TestRunBacktestCommand:
    def test_defaults(self):
        from datetime import date

        cmd = RunBacktestCommand(
            strategy_id=1,
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
        )
        assert cmd.initial_capital == 1000000.0
        assert cmd.commission_rate == 0.0003

    def test_custom_capital(self):
        cmd = RunBacktestCommand(
            strategy_id=1,
            start_date="2024-01-01",
            end_date="2024-12-31",
            initial_capital=500000.0,
            commission_rate=0.001,
        )
        assert cmd.initial_capital == 500000.0
        assert cmd.commission_rate == 0.001


# ─────────────────────────────────────────────
#  queries
# ─────────────────────────────────────────────


class TestGetStrategyQuery:
    def test_create(self):
        q = GetStrategyQuery(strategy_id=1)
        assert q.strategy_id == 1


class TestListStrategiesQuery:
    def test_defaults(self):
        q = ListStrategiesQuery()
        assert q.page == 1
        assert q.page_size == 20
        assert q.status is None
        assert q.strategy_type is None
        assert q.created_by is None

    def test_with_filters(self):
        q = ListStrategiesQuery(status="active", strategy_type="momentum", created_by=7)
        assert q.status == "active"
        assert q.strategy_type == "momentum"


class TestGetStrategySignalsQuery:
    def test_minimal(self):
        q = GetStrategySignalsQuery(strategy_id=1)
        assert q.start_date is None
        assert q.stock_code is None

    def test_with_dates(self):
        from datetime import date

        q = GetStrategySignalsQuery(
            strategy_id=1,
            start_date=date(2024, 1, 1),
            stock_code="000001.SZ",
        )
        assert q.stock_code == "000001.SZ"


class TestGetStrategyBacktestsQuery:
    def test_defaults(self):
        q = GetStrategyBacktestsQuery(strategy_id=1)
        assert q.page == 1
        assert q.page_size == 10


class TestSearchStrategiesQuery:
    def test_create(self):
        q = SearchStrategiesQuery(keyword="均线")
        assert q.keyword == "均线"
        assert q.page == 1
