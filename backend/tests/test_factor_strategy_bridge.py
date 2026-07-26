"""因子→策略反哺机制测试"""

import pytest

from backend.src.apps.strategies.application.factor_strategy_bridge import FactorStrategyBridge
from backend.src.apps.strategies.domain.entities import Strategy, StrategyStatus
from backend.src.apps.strategies.domain.events import FactorCalculated


class MockSyncStrategyRepository:
    """测试用同步策略仓库"""

    def __init__(self):
        self._strategies: dict[int, Strategy] = {}

    def find_all(self) -> list[Strategy]:
        return list(self._strategies.values())

    def find_by_id(self, strategy_id: int) -> Strategy | None:
        return self._strategies.get(strategy_id)

    def save(self, strategy: Strategy) -> Strategy:
        self._strategies[strategy.id] = strategy
        return strategy


class TestFactorStrategyBridge:
    """测试因子→策略反哺桥接器"""

    @pytest.fixture
    def strategy_repo(self):
        """创建测试用策略仓库"""
        return MockSyncStrategyRepository()

    @pytest.fixture
    def bridge(self, strategy_repo):
        """创建桥接器"""
        return FactorStrategyBridge(strategy_repo)

    def test_handle_factor_calculated_links_to_candidate(self, strategy_repo, bridge):
        """测试因子计算完成后关联到候选策略"""
        # 创建候选策略（DRAFT 状态）
        strategy = Strategy(
            id=1,
            name="Test Strategy",
            status=StrategyStatus.DRAFT,
        )
        strategy_repo.save(strategy)

        # 触发因子计算完成事件
        event = FactorCalculated(
            factor_id=100,
            factor_name="PE_RATIO",
            stock_codes=["000001.SZ", "000002.SZ"],
            calculation_time=1.5,
        )
        bridge.handle_factor_calculated(event)

        # 验证因子已关联
        saved = strategy_repo.find_by_id(1)
        assert saved is not None
        assert saved.parameters.get("factor_ids") == [100]
        assert saved.parameters.get("factor_names", {}) == {100: "PE_RATIO"}

    def test_does_not_link_to_archived_strategy(self, strategy_repo, bridge):
        """测试不关联到已归档策略"""
        strategy = Strategy(
            id=2,
            name="Archived Strategy",
            status=StrategyStatus.ARCHIVED,
        )
        strategy_repo.save(strategy)

        event = FactorCalculated(
            factor_id=200,
            factor_name="ROE",
            stock_codes=["000001.SZ"],
        )
        bridge.handle_factor_calculated(event)

        saved = strategy_repo.find_by_id(2)
        assert "factor_ids" not in saved.parameters

    def test_does_not_duplicate_factor(self, strategy_repo, bridge):
        """测试不重复关联同一因子"""
        strategy = Strategy(
            id=3,
            name="Strategy with Factor",
            status=StrategyStatus.DRAFT,
        )
        strategy.parameters = {"factor_ids": [100], "factor_names": {100: "PE_RATIO"}}
        strategy_repo.save(strategy)

        event = FactorCalculated(
            factor_id=100,
            factor_name="PE_RATIO",
            stock_codes=["000001.SZ"],
        )
        bridge.handle_factor_calculated(event)

        saved = strategy_repo.find_by_id(3)
        assert saved.parameters.get("factor_ids") == [100]  # 不重复

    def test_no_candidates_when_no_strategies(self, strategy_repo, bridge):
        """测试无策略时无异常"""
        event = FactorCalculated(
            factor_id=300,
            factor_name="VOLATILITY",
            stock_codes=["000001.SZ"],
        )
        # 不应抛出异常，且 bridge 实例完好
        result = bridge.handle_factor_calculated(event)
        # 无策略时结果应为空
        assert result is None or result == []

    def test_no_candidates_for_live_strategies(self, strategy_repo, bridge):
        """测试实盘中的策略不接收新因子"""
        strategy = Strategy(
            id=4,
            name="Live Strategy",
            status=StrategyStatus.ACTIVE,
        )
        strategy_repo.save(strategy)

        event = FactorCalculated(
            factor_id=400,
            factor_name="MOMENTUM",
            stock_codes=["000001.SZ"],
        )
        bridge.handle_factor_calculated(event)

        saved = strategy_repo.find_by_id(4)
        assert "factor_ids" not in saved.parameters

    def test_links_to_pass_strategy(self, strategy_repo, bridge):
        """测试回测通过的策略可以接收新因子"""
        strategy = Strategy(
            id=5,
            name="Passed Strategy",
            status=StrategyStatus.PASS,
        )
        strategy_repo.save(strategy)

        event = FactorCalculated(
            factor_id=500,
            factor_name="BETA",
            stock_codes=["000001.SZ"],
        )
        bridge.handle_factor_calculated(event)

        saved = strategy_repo.find_by_id(5)
        assert saved.parameters.get("factor_ids") == [500]

    def test_multiple_strategies_receive_factor(self, strategy_repo, bridge):
        """测试多个策略可以同时接收同一因子"""
        for i in range(3):
            strategy = Strategy(
                id=10 + i,
                name=f"Strategy {i}",
                status=StrategyStatus.DRAFT,
            )
            strategy_repo.save(strategy)

        event = FactorCalculated(
            factor_id=600,
            factor_name="VOLUME_RATIO",
            stock_codes=["000001.SZ"],
        )
        bridge.handle_factor_calculated(event)

        # 验证所有策略都收到了因子
        for i in range(3):
            saved = strategy_repo.find_by_id(10 + i)
            assert 600 in saved.parameters.get("factor_ids", [])
