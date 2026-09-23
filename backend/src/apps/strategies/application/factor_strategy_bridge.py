"""因子→策略反哺事件处理器

当因子计算完成时，自动将因子关联到相关策略。
"""

import asyncio
import logging
from typing import TYPE_CHECKING, Protocol

from backend.src.apps.strategies.domain.entities import Strategy
from backend.src.shared.core.events import DomainEvent as CoreDomainEvent
from backend.src.shared.core.events import EventType, event_bus

if TYPE_CHECKING:
    from backend.src.apps.strategies.domain.repositories import StrategyRepository

logger = logging.getLogger(__name__)


class SyncStrategyRepository(Protocol):
    """同步策略仓储接口（用于测试和桥接器）"""

    def find_all(self) -> list[Strategy]:
        """获取所有策略"""
        ...

    def find_by_id(self, strategy_id: int) -> Strategy | None:
        """根据ID获取策略"""
        ...

    def save(self, strategy: Strategy) -> Strategy:
        """保存策略"""
        ...


class AsyncStrategyRepository(Protocol):
    """异步策略仓储接口（生产环境）"""

    async def list_all(self, page: int = 1, page_size: int = 100) -> list[Strategy]: ...

    async def get_by_id(self, strategy_id: int) -> Strategy | None: ...

    async def update(self, strategy: Strategy) -> Strategy: ...


class FactorStrategyBridge:
    """
    因子→策略反哺桥接器

    订阅 FactorCalculated 事件，将计算完成的因子自动关联到候选策略。
    """

    def __init__(self, strategy_repo: "SyncStrategyRepository | AsyncStrategyRepository"):
        self._strategy_repo = strategy_repo
        self._is_async = hasattr(strategy_repo, "list_all") and asyncio.iscoroutinefunction(
            getattr(strategy_repo, "list_all", None)
        )

    def handle_factor_calculated(self, event: CoreDomainEvent) -> None:
        """
        处理因子计算完成事件（同步版本）

        1. 根据因子名称/类别查找候选策略
        2. 将因子ID追加到策略的 factors 列表
        3. 持久化更新
        """
        if self._is_async:
            logger.warning("Async repository detected, use handle_factor_calculated_async")
            return

        try:
            factor_id = (getattr(event, "payload", None) or {}).get("factor_id")
            factor_name = (getattr(event, "payload", None) or {}).get("factor_name", "")
            if factor_id is None:
                factor_id = getattr(event, "factor_id", None)
            if not factor_name:
                factor_name = getattr(event, "factor_name", "")

            if not factor_id:
                logger.warning("FactorCalculated event missing factor_id")
                return

            # 查找候选策略
            candidates = self._find_candidate_strategies_sync(factor_name)
            if not candidates:
                logger.debug(f"No candidate strategies found for factor {factor_name}")
                return

            # 将因子关联到候选策略
            updated_count = 0
            for strategy in candidates:
                if self._link_factor_to_strategy_sync(strategy, factor_id, factor_name):
                    updated_count += 1

            logger.info(f"Factor {factor_name} (id={factor_id}) linked to {updated_count} strategies")

        except Exception as e:
            logger.error(f"Error handling FactorCalculated event: {e}")

    async def handle_factor_calculated_async(self, event: CoreDomainEvent) -> None:
        """
        处理因子计算完成事件（异步版本）

        用于生产环境中与异步仓储配合使用。
        """
        if not self._is_async:
            logger.warning("Sync repository detected, use handle_factor_calculated")
            return

        try:
            factor_id = (getattr(event, "payload", None) or {}).get("factor_id")
            factor_name = (getattr(event, "payload", None) or {}).get("factor_name", "")
            if factor_id is None:
                factor_id = getattr(event, "factor_id", None)
            if not factor_name:
                factor_name = getattr(event, "factor_name", "")

            if not factor_id:
                logger.warning("FactorCalculated event missing factor_id")
                return

            # 查找候选策略
            candidates = await self._find_candidate_strategies_async(factor_name)
            if not candidates:
                logger.debug(f"No candidate strategies found for factor {factor_name}")
                return

            # 将因子关联到候选策略
            updated_count = 0
            for strategy in candidates:
                if await self._link_factor_to_strategy_async(strategy, factor_id, factor_name):
                    updated_count += 1

            logger.info(f"Factor {factor_name} (id={factor_id}) linked to {updated_count} strategies")

        except Exception as e:
            logger.error(f"Error handling FactorCalculated event: {e}")

    def _find_candidate_strategies_sync(self, factor_name: str) -> list[Strategy]:
        """查找候选策略（同步版本）"""
        all_strategies = self._strategy_repo.find_all()
        return [s for s in all_strategies if self._is_candidate_strategy(s, factor_name)]

    async def _find_candidate_strategies_async(self, factor_name: str) -> list[Strategy]:
        """查找候选策略（异步版本）"""
        all_strategies = await self._strategy_repo.list_all(page=1, page_size=1000)
        return [s for s in all_strategies if self._is_candidate_strategy(s, factor_name)]

    def _is_candidate_strategy(self, strategy: Strategy, factor_name: str) -> bool:
        """判断策略是否为候选策略"""
        # 排除已归档和实盘中的策略
        if strategy.status.is_terminal or strategy.status.is_live:
            return False

        # 排除已有该因子的策略
        existing_factors = strategy.parameters.get("factor_ids", [])
        return factor_name not in str(existing_factors)

    def _link_factor_to_strategy_sync(self, strategy: Strategy, factor_id: int, factor_name: str) -> bool:
        """将因子关联到策略（同步版本）"""
        try:
            factor_ids = list(strategy.parameters.get("factor_ids", []))
            factor_names = dict(strategy.parameters.get("factor_names", {}))

            # 添加新因子（避免重复）
            if factor_id not in factor_ids:
                factor_ids.append(factor_id)
                factor_names[factor_id] = factor_name

                strategy.parameters = {
                    **strategy.parameters,
                    "factor_ids": factor_ids,
                    "factor_names": factor_names,
                }

                self._strategy_repo.save(strategy)
                return True

            return False

        except Exception as e:
            logger.error(f"Error linking factor to strategy {strategy.id}: {e}")
            return False

    async def _link_factor_to_strategy_async(self, strategy: Strategy, factor_id: int, factor_name: str) -> bool:
        """将因子关联到策略（异步版本）"""
        try:
            factor_ids = list(strategy.parameters.get("factor_ids", []))
            factor_names = dict(strategy.parameters.get("factor_names", {}))

            if factor_id not in factor_ids:
                factor_ids.append(factor_id)
                factor_names[factor_id] = factor_name

                strategy.parameters = {
                    **strategy.parameters,
                    "factor_ids": factor_ids,
                    "factor_names": factor_names,
                }

                await self._strategy_repo.update(strategy)
                return True

            return False

        except Exception as e:
            logger.error(f"Error linking factor to strategy {strategy.id}: {e}")
            return False


# 全局桥接器实例
_factor_strategy_bridge: FactorStrategyBridge | None = None


def get_factor_strategy_bridge() -> FactorStrategyBridge:
    """获取因子→策略桥接器（延迟初始化）"""
    global _factor_strategy_bridge

    if _factor_strategy_bridge is None:
        from backend.src.apps.strategies.infrastructure.repositories import (
            InMemoryStrategyRepository,
        )

        repo = InMemoryStrategyRepository()
        _factor_strategy_bridge = FactorStrategyBridge(repo)

        # 订阅事件

        event_bus.subscribe(EventType.FACTOR_CALCULATED, _factor_strategy_bridge.handle_factor_calculated)
        logger.info("FactorStrategyBridge subscribed to FactorCalculated events (core bus)")

    return _factor_strategy_bridge


def register_factor_strategy_bridge(strategy_repo: "StrategyRepository") -> FactorStrategyBridge:
    """
    注册因子→策略桥接器（显式注入）

    在应用启动时调用，确保 Repository 正确注入。
    """
    global _factor_strategy_bridge

    _factor_strategy_bridge = FactorStrategyBridge(strategy_repo)
    event_bus.subscribe(EventType.FACTOR_CALCULATED, _factor_strategy_bridge.handle_factor_calculated)
    logger.info("FactorStrategyBridge registered with custom repository (core bus)")

    return _factor_strategy_bridge
