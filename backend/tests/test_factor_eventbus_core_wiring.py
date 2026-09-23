"""ADR-026 回归测试：因子计算完成事件经 core 事件总线分发至桥接器

验证 `FactorCalculated` 已统一到 `backend.src.shared.core.events` 单一真相源，且
`FactorStrategyBridge` 通过 `event_bus.subscribe(EventType.FACTOR_CALCULATED, ...)`
订阅后，发布事件能正确触发因子→策略关联逻辑。
"""

from backend.src.apps.strategies.application.factor_strategy_bridge import FactorStrategyBridge
from backend.src.apps.strategies.domain.entities import Strategy, StrategyStatus
from backend.src.apps.strategies.domain.events import FactorCalculated
from backend.src.shared.core.events import EventType, event_bus


class _SyncRepo:
    """测试用同步策略仓储（与 test_factor_strategy_bridge 中的 MockSyncStrategyRepository 同构）"""

    def __init__(self) -> None:
        self._strategies: dict[int, Strategy] = {}

    def find_all(self) -> list[Strategy]:
        return list(self._strategies.values())

    def find_by_id(self, strategy_id: int) -> Strategy | None:
        return self._strategies.get(strategy_id)

    def save(self, strategy: Strategy) -> Strategy:
        self._strategies[strategy.id] = strategy
        return strategy


def test_factor_calculated_dispatched_via_core_bus():
    """发布 FactorCalculated 经 core 总线 → 桥接器把因子关联到候选策略"""
    repo = _SyncRepo()
    bridge = FactorStrategyBridge(repo)
    event_bus.subscribe(EventType.FACTOR_CALCULATED, bridge.handle_factor_calculated)

    try:
        repo.save(Strategy(id=1, name="Draft Strategy", status=StrategyStatus.DRAFT))

        event = FactorCalculated(factor_id=77, factor_name="PE_RATIO")
        event_bus.publish(event)

        saved = repo.find_by_id(1)
        assert saved is not None
        assert saved.parameters.get("factor_ids") == [77]
        assert saved.parameters.get("factor_names", {}) == {77: "PE_RATIO"}
    finally:
        event_bus.unsubscribe(EventType.FACTOR_CALCULATED, bridge.handle_factor_calculated)


def test_factor_calculated_payload_shape():
    """FactorCalculated 构造后领域字段须镜像进 payload（core handler 读取契约）"""
    event = FactorCalculated(factor_id=9, factor_name="ROE", stock_codes=["000001.SZ"])
    assert event.type is EventType.FACTOR_CALCULATED
    assert event.payload["factor_id"] == 9
    assert event.payload["factor_name"] == "ROE"
    assert event.payload["stock_codes"] == ["000001.SZ"]


def test_bridge_not_subscribed_no_side_effect():
    """未订阅时发布事件不应触发任何关联（隔离性）"""
    repo = _SyncRepo()
    repo.save(Strategy(id=2, name="Draft", status=StrategyStatus.DRAFT))
    # 故意不订阅
    event = FactorCalculated(factor_id=5, factor_name="VOL")
    event_bus.publish(event)
    assert "factor_ids" not in repo.find_by_id(2).parameters
