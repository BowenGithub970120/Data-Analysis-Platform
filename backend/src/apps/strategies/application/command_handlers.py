"""策略研究上下文 - 命令处理器"""

from ..domain.entities import Strategy, StrategyType
from ..infrastructure.repositories import StrategyRepository
from .commands import (
    ActivateStrategyCommand,
    ArchiveStrategyCommand,
    CreateStrategyCommand,
    PauseStrategyCommand,
    UpdateStrategyCommand,
)


class StrategyCommandHandler:
    """策略命令处理器"""

    def __init__(self, repository: StrategyRepository):
        self._repository = repository

    def handle_create_strategy(self, command: CreateStrategyCommand) -> Strategy:
        """处理创建策略命令"""
        strategy = Strategy(
            name=command.name,
            code=command.code,
            strategy_type=StrategyType(command.strategy_type)
            if command.strategy_type
            else StrategyType.TREND_FOLLOWING,
            market_type=command.market_type or "stock",
            parameters=command.parameters or {},
            created_by=command.created_by,
        )
        return self._repository.save(strategy)

    def handle_update_strategy(self, command: UpdateStrategyCommand) -> Strategy | None:
        """处理更新策略命令"""
        strategy = self._repository.get_by_id(command.strategy_id)
        if strategy is None:
            return None

        if command.name is not None:
            strategy.name = command.name
        if command.code is not None:
            strategy.code = command.code
        if command.parameters is not None:
            strategy.update_parameters(command.parameters)

        return self._repository.save(strategy)

    def handle_activate_strategy(self, command: ActivateStrategyCommand) -> Strategy | None:
        """处理激活策略命令"""
        strategy = self._repository.get_by_id(command.strategy_id)
        if strategy is None:
            raise ValueError(f"策略不存在: {command.strategy_id}")

        strategy.activate()
        return self._repository.save(strategy)

    def handle_pause_strategy(self, command: PauseStrategyCommand) -> Strategy | None:
        """处理暂停策略命令"""
        strategy = self._repository.get_by_id(command.strategy_id)
        if strategy is None:
            raise ValueError(f"策略不存在: {command.strategy_id}")

        strategy.pause()
        return self._repository.save(strategy)

    def handle_archive_strategy(self, command: ArchiveStrategyCommand) -> Strategy | None:
        """处理归档策略命令"""
        strategy = self._repository.get_by_id(command.strategy_id)
        if strategy is None:
            raise ValueError(f"策略不存在: {command.strategy_id}")

        strategy.archive()
        return self._repository.save(strategy)
