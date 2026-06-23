"""回测交易上下文 - 领域事件"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4


@dataclass
class DomainEvent:
    """领域事件基类"""

    event_id: UUID = field(default_factory=uuid4)
    occurred_on: datetime = field(default_factory=datetime.now)

    @property
    def event_type(self) -> str:
        return self.__class__.__name__

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": str(self.event_id),
            "event_type": self.event_type,
            "occurred_on": self.occurred_on.isoformat(),
        }


@dataclass
class BacktestStarted(DomainEvent):
    """回测开始事件"""

    backtest_id: int = 0
    strategy_id: int = 0
    start_date: str = ""
    end_date: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "backtest_id": self.backtest_id,
                "strategy_id": self.strategy_id,
                "start_date": self.start_date,
                "end_date": self.end_date,
            }
        )
        return data


@dataclass
class BacktestProgress(DomainEvent):
    """回测进度事件"""

    backtest_id: int = 0
    progress: float = 0.0  # 0-100
    current_date: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "backtest_id": self.backtest_id,
                "progress": self.progress,
                "current_date": self.current_date,
            }
        )
        return data


@dataclass
class BacktestCompleted(DomainEvent):
    """回测完成事件"""

    backtest_id: int = 0
    strategy_id: int = 0
    total_return: float = 0.0
    sharpe_ratio: float = 0.0
    max_drawdown: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "backtest_id": self.backtest_id,
                "strategy_id": self.strategy_id,
                "total_return": self.total_return,
                "sharpe_ratio": self.sharpe_ratio,
                "max_drawdown": self.max_drawdown,
            }
        )
        return data


@dataclass
class BacktestFailed(DomainEvent):
    """回测失败事件"""

    backtest_id: int = 0
    error_message: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "backtest_id": self.backtest_id,
                "error_message": self.error_message,
            }
        )
        return data


@dataclass
class OrderFilled(DomainEvent):
    """订单成交事件"""

    backtest_id: int = 0
    order_id: int = 0
    stock_code: str = ""
    side: str = ""  # buy, sell
    price: float = 0.0
    quantity: int = 0

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "backtest_id": self.backtest_id,
                "order_id": self.order_id,
                "stock_code": self.stock_code,
                "side": self.side,
                "price": self.price,
                "quantity": self.quantity,
            }
        )
        return data
