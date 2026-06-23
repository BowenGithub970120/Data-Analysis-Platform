"""
策略研究上下文 - domain/services 测试
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import pytest
from apps.strategies.application.command_handlers import StrategyCommandHandler
from apps.strategies.application.commands import CreateStrategyCommand
from apps.strategies.domain.entities import Strategy, StrategyStatus, StrategyType
from apps.strategies.domain.events import (
    SignalGenerated,
    StrategyActivated,
    StrategyCreated,
    StrategyPaused,
    StrategyUpdated,
)
from apps.strategies.domain.services import StrategyService
from apps.strategies.infrastructure.repositories import InMemoryStrategyRepository

# ─────────────────────────────────────────────
#  fixtures
# ─────────────────────────────────────────────


@pytest.fixture
def service():
    return StrategyService()


@pytest.fixture
def repo():
    return InMemoryStrategyRepository()


@pytest.fixture
def handler(repo):
    return StrategyCommandHandler(repository=repo)


@pytest.fixture
def saved_strategy(handler):
    cmd = CreateStrategyCommand(
        name="测试策略",
        code="def run(): pass",
        strategy_type="trend_following",
    )
    return handler.handle_create_strategy(cmd)


# ─────────────────────────────────────────────
#  create_strategy
# ─────────────────────────────────────────────


class TestCreateStrategy:
    def test_returns_strategy_with_correct_fields(self, service):
        s = service.create_strategy(
            name="S",
            code="pass",
            strategy_type=StrategyType.TREND_FOLLOWING,
        )
        assert isinstance(s, Strategy)
        assert s.name == "S"
        assert s.code == "pass"
        assert s.strategy_type == StrategyType.TREND_FOLLOWING
        assert s.status == StrategyStatus.DRAFT

    def test_defaults(self, service):
        s = service.create_strategy(
            name="D",
            code="pass",
            strategy_type=StrategyType.MEAN_REVERSION,
        )
        assert s.market_type == "stock"
        assert s.parameters == {}

    def test_emits_strategy_created_event(self, service):
        service.create_strategy(
            name="E",
            code="pass",
            strategy_type=StrategyType.TREND_FOLLOWING,
            created_by=7,
        )
        events = service.get_and_clear_events()
        assert any(isinstance(e, StrategyCreated) for e in events)
        created_event = [e for e in events if isinstance(e, StrategyCreated)][0]
        assert created_event.strategy_name == "E"
        assert created_event.created_by == 7


# ─────────────────────────────────────────────
#  activate_strategy
# ─────────────────────────────────────────────


class TestActivateStrategy:
    def test_calls_activate_and_emits_event(self, service, saved_strategy, repo):
        saved_strategy.status = StrategyStatus.LIVE_READY
        repo.save(saved_strategy)

        result = service.activate_strategy(saved_strategy)
        assert result.status == StrategyStatus.ACTIVE

        events = service.get_and_clear_events()
        assert any(isinstance(e, StrategyActivated) for e in events)

    def test_invalid_state_raises(self, service):
        s = Strategy(name="X", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        # DRAFT 不允许 activate
        with pytest.raises(ValueError):
            service.activate_strategy(s)


# ─────────────────────────────────────────────
#  pause_strategy
# ─────────────────────────────────────────────


class TestPauseStrategy:
    def test_calls_pause_and_emits_event(self, service, repo, handler):
        cmd = CreateStrategyCommand(name="P", code="pass", strategy_type="trend_following")
        s = handler.handle_create_strategy(cmd)
        s.status = StrategyStatus.ACTIVE
        repo.save(s)

        result = service.pause_strategy(s, reason="止损")
        assert result.status == StrategyStatus.PAUSED

        events = service.get_and_clear_events()
        assert any(isinstance(e, StrategyPaused) for e in events)

    def test_invalid_state_raises(self, service):
        s = Strategy(name="X", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        with pytest.raises(ValueError):
            service.pause_strategy(s)


# ─────────────────────────────────────────────
#  update_parameters
# ─────────────────────────────────────────────


class TestUpdateParameters:
    def test_updates_and_emits_event(self, service, saved_strategy, repo):
        old = saved_strategy.parameters.copy()
        new_params = {"window": 20, "threshold": 0.05}

        result = service.update_parameters(saved_strategy, new_params)
        assert result.parameters == new_params

        events = service.get_and_clear_events()
        assert any(isinstance(e, StrategyUpdated) for e in events)
        updated_event = [e for e in events if isinstance(e, StrategyUpdated)][0]
        assert updated_event.updated_fields["parameters"]["old"] == old
        assert updated_event.updated_fields["parameters"]["new"] == new_params


# ─────────────────────────────────────────────
#  generate_signals
# ─────────────────────────────────────────────


class TestGenerateSignals:
    def test_buy_signal_when_ma_bullish(self, service, saved_strategy):
        market_data = {
            "000001.SZ": {"price": 11.0, "ma5": 10.5, "ma10": 10.0},
        }
        signals = service.generate_signals(saved_strategy, ["000001.SZ"], market_data)
        assert len(signals) == 1
        assert signals[0].signal_type == "buy"
        assert 0 < signals[0].strength <= 1.0

    def test_sell_signal_when_ma_bearish(self, service, saved_strategy):
        market_data = {
            "000001.SZ": {"price": 9.5, "ma5": 9.8, "ma10": 10.0},
        }
        signals = service.generate_signals(saved_strategy, ["000001.SZ"], market_data)
        assert signals[0].signal_type == "sell"

    def test_hold_signal_when_neutral(self, service, saved_strategy):
        market_data = {
            "000001.SZ": {"price": 10.0, "ma5": 10.0, "ma10": 10.0},
        }
        signals = service.generate_signals(saved_strategy, ["000001.SZ"], market_data)
        assert signals[0].signal_type == "hold"
        assert signals[0].strength == 0.5

    def test_emits_signal_generated_event(self, service, saved_strategy):
        market_data = {"000001.SZ": {"price": 11.0, "ma5": 10.5, "ma10": 10.0}}
        service.generate_signals(saved_strategy, ["000001.SZ"], market_data)
        events = service.get_and_clear_events()
        assert any(isinstance(e, SignalGenerated) for e in events)

    def test_multiple_stocks(self, service, saved_strategy):
        market_data = {
            "000001.SZ": {"price": 11.0, "ma5": 10.5, "ma10": 10.0},
            "600000.SH": {"price": 8.0, "ma5": 7.5, "ma10": 7.0},
        }
        signals = service.generate_signals(saved_strategy, ["000001.SZ", "600000.SH"], market_data)
        assert len(signals) == 2


# ─────────────────────────────────────────────
#  get_and_clear_events
# ─────────────────────────────────────────────


class TestGetAndClearEvents:
    def test_clears_after_get(self, service):
        service.create_strategy(name="C", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        events1 = service.get_and_clear_events()
        assert len(events1) >= 1

        events2 = service.get_and_clear_events()
        assert events2 == []

    def test_returns_copy(self, service):
        service.create_strategy(name="C2", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        events = service.get_and_clear_events()
        # 修改返回值不影响内部状态
        events.append("fake")
        assert len(service._events) == 0
