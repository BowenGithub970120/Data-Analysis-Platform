"""策略研究上下文 - 领域服务"""

from datetime import datetime
from typing import Any

from .entities import Signal, Strategy, StrategyStatus, StrategyType
from .events import SignalGenerated, StrategyActivated, StrategyCreated, StrategyPaused, StrategyUpdated


class StrategyService:
    """
    策略领域服务

    封装策略相关的业务逻辑。
    对应原 services/strategy_service.py 的核心功能。
    """

    def __init__(self):
        self._events: list[Any] = []

    def create_strategy(
        self,
        name: str,
        code: str,
        strategy_type: StrategyType,
        market_type: str = "stock",
        parameters: dict[str, Any] | None = None,
        created_by: int | None = None,
    ) -> Strategy:
        """
        创建新策略

        Args:
            name: 策略名称
            code: 策略代码
            strategy_type: 策略类型
            market_type: 市场类型
            parameters: 策略参数
            created_by: 创建人ID

        Returns:
            Strategy: 创建的策略实体
        """
        strategy = Strategy(
            name=name,
            code=code,
            strategy_type=strategy_type,
            market_type=market_type,
            parameters=parameters or {},
            created_by=created_by,
            status=StrategyStatus.DRAFT,
        )

        # 发布领域事件
        self._events.append(
            StrategyCreated(
                strategy_id=strategy.id or 0,
                strategy_name=strategy.name,
                strategy_type=strategy.strategy_type.value,
                created_by=created_by,
            )
        )

        return strategy

    def activate_strategy(self, strategy: Strategy) -> Strategy:
        """
        激活策略

        Args:
            strategy: 策略实体

        Returns:
            Strategy: 更新后的策略
        """
        strategy.activate()
        self._events.append(StrategyActivated(strategy_id=strategy.id or 0))
        return strategy

    def pause_strategy(self, strategy: Strategy, reason: str | None = None) -> Strategy:
        """
        暂停策略

        Args:
            strategy: 策略实体
            reason: 暂停原因

        Returns:
            Strategy: 更新后的策略
        """
        strategy.pause()
        self._events.append(
            StrategyPaused(
                strategy_id=strategy.id or 0,
                reason=reason,
            )
        )
        return strategy

    def update_parameters(self, strategy: Strategy, parameters: dict[str, Any]) -> Strategy:
        """
        更新策略参数

        Args:
            strategy: 策略实体
            parameters: 新参数

        Returns:
            Strategy: 更新后的策略
        """
        old_params = strategy.parameters.copy()
        strategy.update_parameters(parameters)
        self._events.append(
            StrategyUpdated(
                strategy_id=strategy.id or 0,
                updated_fields={"parameters": {"old": old_params, "new": parameters}},
            )
        )
        return strategy

    def generate_signals(self, strategy: Strategy, stock_codes: list[str], market_data: dict[str, Any]) -> list[Signal]:
        """
        基于策略和市场数据生成交易信号

        Args:
            strategy: 策略实体
            stock_codes: 股票代码列表
            market_data: 市场数据

        Returns:
            List[Signal]: 生成的信号列表
        """
        signals = []

        for code in stock_codes:
            # 简化逻辑：实际应该根据策略代码计算信号
            data = market_data.get(code, {})
            price = data.get("price", 0)
            ma = data.get("ma5", 0)
            ma10 = data.get("ma10", 0)

            # 简单金叉死叉策略
            if ma > ma10 and price > ma:
                signal_type = "buy"
                strength = min(1.0, (ma - ma10) / ma10)
            elif ma < ma10 and price < ma:
                signal_type = "sell"
                strength = min(1.0, (ma10 - ma) / ma10)
            else:
                signal_type = "hold"
                strength = 0.5

            signal = Signal(
                strategy_id=strategy.id or 0,
                stock_code=code,
                signal_type=signal_type,
                strength=strength,
                price=price,
                timestamp=datetime.now(),
            )
            signals.append(signal)

            # 发布信号事件
            self._events.append(
                SignalGenerated(
                    strategy_id=strategy.id or 0,
                    stock_code=code,
                    signal_type=signal_type,
                    strength=strength,
                )
            )

        return signals

    def get_and_clear_events(self) -> list[Any]:
        """获取并清除所有待发布的事件"""
        events = self._events.copy()
        self._events.clear()
        return events
