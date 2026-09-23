"""策略研究上下文 - 领域事件"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from backend.src.shared.core.events import DomainEvent as CoreDomainEvent
from backend.src.shared.core.events import EventType


@dataclass
class DomainEvent:
    """领域事件基类"""

    event_id: UUID = field(default_factory=uuid4)
    occurred_on: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": str(self.event_id),
            "event_type": self.__class__.__name__,
            "occurred_on": self.occurred_on.isoformat(),
        }


@dataclass
class StrategyCreated(DomainEvent):
    """策略创建事件"""

    strategy_id: int = 0
    strategy_name: str = ""
    strategy_type: str = ""
    created_by: int | None = None

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "strategy_id": self.strategy_id,
                "strategy_name": self.strategy_name,
                "strategy_type": self.strategy_type,
                "created_by": self.created_by,
            }
        )
        return data


@dataclass
class StrategyUpdated(DomainEvent):
    """策略更新事件"""

    strategy_id: int = 0
    updated_fields: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "strategy_id": self.strategy_id,
                "updated_fields": self.updated_fields,
            }
        )
        return data


@dataclass
class StrategyActivated(DomainEvent):
    """策略激活事件"""

    strategy_id: int = 0

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update({"strategy_id": self.strategy_id})
        return data


@dataclass
class StrategyPaused(DomainEvent):
    """策略暂停事件"""

    strategy_id: int = 0
    reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "strategy_id": self.strategy_id,
                "reason": self.reason,
            }
        )
        return data


@dataclass
class FactorCalculated(CoreDomainEvent):
    """因子计算完成事件（ADR-026：统一至 core.events 总线）

    type/aggregate_id 取默认值；领域字段在 __post_init__ 中镜像进 payload，
    供 core 总线 handler 以 event.payload 读取；保留字段本身以兼容既有构造点。
    """

    type: EventType = EventType.FACTOR_CALCULATED
    aggregate_id: str = ""
    factor_id: int = 0
    factor_name: str = ""
    stock_codes: list = field(default_factory=list)
    calculation_time: float = 0.0  # 计算耗时(秒)

    def __post_init__(self) -> None:
        self.payload = {
            "factor_id": self.factor_id,
            "factor_name": self.factor_name,
            "stock_codes": self.stock_codes,
            "calculation_time": self.calculation_time,
        }


@dataclass
class SignalGenerated(DomainEvent):
    """信号生成事件"""

    strategy_id: int = 0
    stock_code: str = ""
    signal_type: str = ""  # buy, sell, hold
    strength: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "strategy_id": self.strategy_id,
                "stock_code": self.stock_code,
                "signal_type": self.signal_type,
                "strength": self.strength,
            }
        )
        return data
