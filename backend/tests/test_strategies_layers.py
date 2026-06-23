"""Strategies DDD 模块测试"""

from datetime import date

import pytest

from backend.src.apps.strategies.domain.entities import (
    Factor,
    Signal,
    Strategy,
    StrategyStatus,
    StrategyType,
)
from backend.src.apps.strategies.domain.repositories import (
    FactorRepository,
    SignalRepository,
    StrategyRepository,
)
from backend.src.apps.strategies.domain.value_objects import (
    DateRange,
    StockCode,
    StrategyConfig,
)


# ===== Domain: Entities =====
class TestStrategyEntity:
    def test_create_strategy_defaults(self):
        s = Strategy(name="双均线策略")
        assert s.name == "双均线策略"
        assert s.status == StrategyStatus.DRAFT
        assert s.strategy_type == StrategyType.TREND_FOLLOWING

    def test_activate_strategy(self):
        # 根据状态机：DRAFT → BACKTESTING → PASS → PAPER → LIVE_READY → ACTIVE
        s = Strategy(name="测试", status=StrategyStatus.LIVE_READY)
        s.activate()
        assert s.status == StrategyStatus.ACTIVE

    def test_pause_strategy(self):
        s = Strategy(name="测试", status=StrategyStatus.ACTIVE)
        s.pause()
        assert s.status == StrategyStatus.PAUSED

    def test_archive_strategy(self):
        s = Strategy(name="测试")
        s.archive()
        assert s.status == StrategyStatus.ARCHIVED

    def test_activate_only_from_live_ready(self):
        # 只有 LIVE_READY 状态才能激活，DRAFT 状态应抛异常
        s = Strategy(name="测试")  # 默认 DRAFT 状态
        with pytest.raises(ValueError, match="不允许激活"):
            s.activate()

    def test_update_parameters(self):
        s = Strategy(name="测试")
        params = {"short_window": 5, "long_window": 20}
        s.update_parameters(params)
        assert s.parameters["short_window"] == 5

    def test_to_dict(self):
        s = Strategy(name="测试", strategy_type=StrategyType.MEAN_REVERSION)
        d = s.to_dict()
        assert d["name"] == "测试"
        assert d["strategy_type"] == "mean_reversion"


class TestFactorEntity:
    def test_create_factor_defaults(self):
        f = Factor(name="动量因子")
        assert f.name == "动量因子"
        assert f.category == "alpha"

    def test_factor_to_dict(self):
        f = Factor(name="因子1", category="risk", expression="close / close.shift(20)")
        d = f.to_dict()
        assert d["category"] == "risk"
        assert "expression" in d


class TestSignalEntity:
    def test_create_signal_defaults(self):
        sig = Signal(strategy_id=1, stock_code="000001", signal_type="buy")
        assert sig.strategy_id == 1
        assert sig.stock_code == "000001"
        assert sig.signal_type == "buy"
        assert sig.strength == 0.5

    def test_signal_to_dict(self):
        sig = Signal(strategy_id=1, stock_code="000001", signal_type="sell", price=10.5)
        d = sig.to_dict()
        assert d["price"] == 10.5


# ===== Domain: Value Objects =====
class TestStockCode:
    def test_create_stock_code(self):
        sc = StockCode("000001")
        assert str(sc) == "000001"

    def test_invalid_stock_code_length(self):
        with pytest.raises(ValueError):
            StockCode("12345")

    def test_invalid_stock_code_non_digits(self):
        with pytest.raises(ValueError):
            StockCode("ABC123")

    def test_exchange_sz(self):
        sc = StockCode("000001")
        assert sc.exchange == "SZ"

    def test_exchange_sh(self):
        sc = StockCode("600000")
        assert sc.exchange == "SH"


class TestDateRange:
    def test_create_date_range(self):
        dr = DateRange(start_date=date(2024, 1, 1), end_date=date(2024, 12, 31))
        assert dr.days == 365

    def test_invalid_date_range(self):
        with pytest.raises(ValueError):
            DateRange(start_date=date(2024, 12, 31), end_date=date(2024, 1, 1))

    def test_contains(self):
        dr = DateRange(start_date=date(2024, 1, 1), end_date=date(2024, 12, 31))
        assert dr.contains(date(2024, 6, 15)) is True
        assert dr.contains(date(2023, 12, 31)) is False

    def test_days(self):
        dr = DateRange(start_date=date(2024, 1, 1), end_date=date(2024, 1, 31))
        assert dr.days == 30


class TestStrategyConfig:
    def test_default_config(self):
        cfg = StrategyConfig()
        assert cfg.initial_capital == 1000000.0
        assert cfg.commission_rate == 0.0003

    def test_invalid_initial_capital(self):
        with pytest.raises(ValueError):
            StrategyConfig(initial_capital=0)

    def test_invalid_commission_rate(self):
        with pytest.raises(ValueError):
            StrategyConfig(commission_rate=1.5)

    def test_invalid_max_position(self):
        with pytest.raises(ValueError):
            StrategyConfig(max_position=1.5)


# ===== Domain: Repository Interfaces =====
class TestStrategyRepositoryInterface:
    def test_interface_has_required_methods(self):
        assert hasattr(StrategyRepository, "save")
        assert hasattr(StrategyRepository, "get_by_id")
        assert hasattr(StrategyRepository, "find_by_status")
        assert hasattr(StrategyRepository, "list_all")


class TestFactorRepositoryInterface:
    def test_interface_has_required_methods(self):
        assert hasattr(FactorRepository, "save")
        assert hasattr(FactorRepository, "get_by_id")
        assert hasattr(FactorRepository, "list_by_category")


class TestSignalRepositoryInterface:
    def test_interface_has_required_methods(self):
        assert hasattr(SignalRepository, "save")
        assert hasattr(SignalRepository, "list_by_strategy")
        assert hasattr(SignalRepository, "list_recent")
