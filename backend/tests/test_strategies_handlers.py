"""
策略研究上下文 - command_handlers / query_handlers 测试
"""

import sys
from pathlib import Path

# 将 backend/src 加入 sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import pytest
from apps.strategies.application.command_handlers import StrategyCommandHandler
from apps.strategies.application.commands import (
    ActivateStrategyCommand,
    ArchiveStrategyCommand,
    CreateStrategyCommand,
    PauseStrategyCommand,
    UpdateStrategyCommand,
)
from apps.strategies.application.queries import (
    GetStrategyQuery,
    ListStrategiesQuery,
    SearchStrategiesQuery,
)
from apps.strategies.application.query_handlers import StrategyQueryHandler
from apps.strategies.domain.entities import Strategy, StrategyStatus, StrategyType
from apps.strategies.infrastructure.repositories import InMemoryStrategyRepository

# ─────────────────────────────────────────────
#  fixtures
# ─────────────────────────────────────────────


@pytest.fixture
def repo():
    return InMemoryStrategyRepository()


@pytest.fixture
def handler(repo):
    return StrategyCommandHandler(repository=repo)


@pytest.fixture
def query_handler(repo):
    return StrategyQueryHandler(repository=repo)


@pytest.fixture
def saved_strategy(handler):
    """创建一个已保存的策略，状态 DRAFT"""
    cmd = CreateStrategyCommand(
        name="测试策略",
        code="def run(): pass",
        strategy_type="trend_following",
        market_type="stock",
        created_by=1,
    )
    return handler.handle_create_strategy(cmd)


# ─────────────────────────────────────────────
#  CreateStrategyCommand
# ─────────────────────────────────────────────


class TestHandleCreateStrategy:
    def test_creates_and_persists(self, handler, repo):
        cmd = CreateStrategyCommand(
            name="均线策略",
            code="def alpha(): pass",
            strategy_type="mean_reversion",
            market_type="crypto",
            parameters={"window": 20},
            created_by=42,
        )
        result = handler.handle_create_strategy(cmd)

        assert result.id is not None
        assert result.name == "均线策略"
        assert result.strategy_type == StrategyType.MEAN_REVERSION
        assert result.market_type == "crypto"
        assert result.parameters == {"window": 20}
        assert result.status == StrategyStatus.DRAFT

    def test_defaults(self, handler):
        cmd = CreateStrategyCommand(
            name="S",
            code="pass",
            strategy_type="trend_following",
        )
        result = handler.handle_create_strategy(cmd)
        assert result.market_type == "stock"
        assert result.parameters == {}


# ─────────────────────────────────────────────
#  UpdateStrategyCommand
# ─────────────────────────────────────────────


class TestHandleUpdateStrategy:
    def test_update_name_and_code(self, handler, saved_strategy):
        cmd = UpdateStrategyCommand(strategy_id=saved_strategy.id, name="新名字", code="new code")
        result = handler.handle_update_strategy(cmd)

        assert result is not None
        assert result.name == "新名字"
        assert result.code == "new code"

    def test_update_parameters(self, handler, saved_strategy):
        cmd = UpdateStrategyCommand(strategy_id=saved_strategy.id, parameters={"window": 30})
        result = handler.handle_update_strategy(cmd)
        assert result.parameters == {"window": 30}

    def test_not_found_returns_none(self, handler):
        cmd = UpdateStrategyCommand(strategy_id=999)
        assert handler.handle_update_strategy(cmd) is None


# ─────────────────────────────────────────────
#  ActivateStrategyCommand
# ─────────────────────────────────────────────


class TestHandleActivateStrategy:
    def test_activate_from_live_ready(self, handler, repo):
        """只有 LIVE_READY 状态允许激活"""
        cmd_create = CreateStrategyCommand(name="A", code="pass", strategy_type="trend_following")
        s = handler.handle_create_strategy(cmd_create)
        s.status = StrategyStatus.LIVE_READY  # 直接跳到就绪态（测试用）
        repo.save(s)

        cmd = ActivateStrategyCommand(strategy_id=s.id)
        result = handler.handle_activate_strategy(cmd)
        assert result.status == StrategyStatus.ACTIVE

    def test_not_found_raises(self, handler):
        with pytest.raises(ValueError, match="策略不存在"):
            handler.handle_activate_strategy(ActivateStrategyCommand(strategy_id=999))


# ─────────────────────────────────────────────
#  PauseStrategyCommand
# ─────────────────────────────────────────────


class TestHandlePauseStrategy:
    def test_pause_from_active(self, handler, repo):
        cmd_create = CreateStrategyCommand(name="P", code="pass", strategy_type="trend_following")
        s = handler.handle_create_strategy(cmd_create)
        s.status = StrategyStatus.ACTIVE
        repo.save(s)

        cmd = PauseStrategyCommand(strategy_id=s.id, reason="止损")
        result = handler.handle_pause_strategy(cmd)
        assert result.status == StrategyStatus.PAUSED

    def test_not_found_raises(self, handler):
        with pytest.raises(ValueError, match="策略不存在"):
            handler.handle_pause_strategy(PauseStrategyCommand(strategy_id=999))


# ─────────────────────────────────────────────
#  ArchiveStrategyCommand
# ─────────────────────────────────────────────


class TestHandleArchiveStrategy:
    def test_archive_from_terminal_state(self, handler, repo):
        cmd_create = CreateStrategyCommand(name="ARC", code="pass", strategy_type="trend_following")
        s = handler.handle_create_strategy(cmd_create)
        s.status = StrategyStatus.ARCHIVED  # 终态可归档
        repo.save(s)

        cmd = ArchiveStrategyCommand(strategy_id=s.id)
        result = handler.handle_archive_strategy(cmd)
        assert result.status == StrategyStatus.ARCHIVED

    def test_not_found_raises(self, handler):
        with pytest.raises(ValueError, match="策略不存在"):
            handler.handle_archive_strategy(ArchiveStrategyCommand(strategy_id=999))


# ─────────────────────────────────────────────
#  Query: GetStrategyQuery
# ─────────────────────────────────────────────


class TestHandleGetStrategy:
    def test_found(self, query_handler, saved_strategy):
        q = GetStrategyQuery(strategy_id=saved_strategy.id)
        result = query_handler.handle_get_strategy(q)
        assert result is not None
        assert result.id == saved_strategy.id

    def test_not_found_returns_none(self, query_handler):
        q = GetStrategyQuery(strategy_id=999)
        assert query_handler.handle_get_strategy(q) is None


# ─────────────────────────────────────────────
#  Query: ListStrategiesQuery
# ─────────────────────────────────────────────


class TestHandleListStrategies:
    def test_pagination(self, handler, query_handler):
        for i in range(5):
            cmd = CreateStrategyCommand(name=f"S{i}", code="pass", strategy_type="trend_following")
            handler.handle_create_strategy(cmd)

        q = ListStrategiesQuery(page=1, page_size=3)
        result, _ = query_handler.handle_list_strategies(q)
        assert len(result) == 3

    def test_filter_by_status(self, handler, query_handler):
        cmd = CreateStrategyCommand(name="DRAFT1", code="pass", strategy_type="trend_following")
        handler.handle_create_strategy(cmd)

        q = ListStrategiesQuery(status="active")
        result, _ = query_handler.handle_list_strategies(q)
        assert len(result) == 0  # 全部是 DRAFT


# ─────────────────────────────────────────────
#  Query: SearchStrategiesQuery
# ─────────────────────────────────────────────


class TestHandleSearchStrategies:
    def test_search_by_name(self, handler, query_handler):
        cmd = CreateStrategyCommand(name="均线突破策略", code="pass", strategy_type="trend_following")
        handler.handle_create_strategy(cmd)

        q = SearchStrategiesQuery(keyword="均线")
        result = query_handler.handle_search_strategies(q)
        assert len(result) >= 1
        assert "均线" in result[0].name


# ─────────────────────────────────────────────
#  Strategy实体状态机方法（补充 entities.py 未覆盖行）
# ─────────────────────────────────────────────


class TestStrategyStatusProperties:
    """测试 StrategyStatus 的各 property（entities.py 33/38/48/58）"""

    def test_can_backtest(self):
        assert StrategyStatus.DRAFT.can_backtest is True
        assert StrategyStatus.FAIL.can_backtest is True
        assert StrategyStatus.PASS.can_backtest is False

    def test_can_paper(self):
        assert StrategyStatus.PASS.can_paper is True
        assert StrategyStatus.ACTIVE.can_paper is False

    def test_can_live(self):
        assert StrategyStatus.LIVE_READY.can_live is True
        assert StrategyStatus.DRAFT.can_live is False

    def test_is_live(self):
        assert StrategyStatus.ACTIVE.is_live is True
        assert StrategyStatus.PAUSED.is_live is True
        assert StrategyStatus.DRAFT.is_live is False

    def test_is_terminal(self):
        assert StrategyStatus.ARCHIVED.is_terminal is True
        assert StrategyStatus.ACTIVE.is_terminal is False

    def test_is_mature(self):
        assert StrategyStatus.ACTIVE.is_mature is True
        assert StrategyStatus.LIVE_READY.is_mature is True
        assert StrategyStatus.DRAFT.is_mature is False


class TestStrategyStateMachine:
    """测试 Strategy 实体各状态转移方法"""

    def test_start_backtest_from_draft(self):
        s = Strategy(name="B", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        s.start_backtest()
        assert s.status == StrategyStatus.BACKTESTING

    def test_start_backtest_from_fail(self):
        s = Strategy(name="B2", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        s.status = StrategyStatus.FAIL
        s.start_backtest()
        assert s.status == StrategyStatus.BACKTESTING

    def test_start_backtest_invalid_raises(self):
        s = Strategy(name="B3", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        s.status = StrategyStatus.PASS
        with pytest.raises(ValueError, match="不允许开始回测"):
            s.start_backtest()

    def test_pass_backtest(self):
        s = Strategy(name="P", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        s.start_backtest()
        s.pass_backtest({"sharpe": 1.5})
        assert s.status == StrategyStatus.PASS
        assert s.parameters["backtest_metrics"] == {"sharpe": 1.5}

    def test_pass_backtest_no_metrics(self):
        s = Strategy(name="P2", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        s.start_backtest()
        s.pass_backtest()
        assert s.status == StrategyStatus.PASS
        assert "backtest_metrics" not in s.parameters

    def test_pass_backtest_invalid_raises(self):
        s = Strategy(name="P3", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        with pytest.raises(ValueError, match="不允许标记为通过"):
            s.pass_backtest()

    def test_fail_backtest(self):
        s = Strategy(name="F", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        s.start_backtest()
        s.fail_backtest("wrong params")
        assert s.status == StrategyStatus.FAIL
        assert s.parameters["fail_reason"] == "wrong params"

    def test_start_paper_from_pass(self):
        s = Strategy(name="SP", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        s.status = StrategyStatus.PASS
        s.start_paper()
        assert s.status == StrategyStatus.PAPER

    def test_start_paper_invalid_raises(self):
        s = Strategy(name="SP2", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        with pytest.raises(ValueError, match="不允许开始模拟交易"):
            s.start_paper()

    def test_ready_for_live_from_paper(self):
        s = Strategy(name="RL", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        s.status = StrategyStatus.PAPER
        s.ready_for_live()
        assert s.status == StrategyStatus.LIVE_READY

    def test_ready_for_live_invalid_raises(self):
        s = Strategy(name="RL2", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        with pytest.raises(ValueError, match="不允许标记为实盘就绪"):
            s.ready_for_live()

    def test_resume_from_paused(self):
        s = Strategy(name="R", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        s.status = StrategyStatus.PAUSED
        s.resume()
        assert s.status == StrategyStatus.ACTIVE

    def test_resume_invalid_raises(self):
        s = Strategy(name="R2", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        with pytest.raises(ValueError, match="不允许恢复"):
            s.resume()

    def test_archive_from_terminal(self):
        s = Strategy(name="ARC", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        s.status = StrategyStatus.ARCHIVED
        s.archive()
        assert s.status == StrategyStatus.ARCHIVED  # 已经是终态，不变

    def test_archive_from_active(self):
        s = Strategy(name="ARC2", code="pass", strategy_type=StrategyType.TREND_FOLLOWING)
        s.status = StrategyStatus.ACTIVE
        s.archive()
        assert s.status == StrategyStatus.ARCHIVED


class TestStrategyToDict:
    """测试 to_dict 方法"""

    def test_to_dict_keys(self):
        s = Strategy(
            id=1,
            name="TD",
            code="pass",
            strategy_type=StrategyType.MEAN_REVERSION,
            market_type="crypto",
            created_by=5,
        )
        d = s.to_dict()
        assert d["id"] == 1
        assert d["name"] == "TD"
        assert d["strategy_type"] == "mean_reversion"
        assert d["market_type"] == "crypto"
        assert d["status"] == "draft"
        assert "created_at" in d
        assert "updated_at" in d
        assert d["created_by"] == 5
