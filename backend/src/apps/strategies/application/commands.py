"""策略研究上下文 - 命令（写操作）"""

from dataclasses import dataclass
from datetime import date
from typing import Any


@dataclass
class CreateStrategyCommand:
    """创建策略命令"""

    name: str
    code: str
    strategy_type: str
    market_type: str = "stock"
    parameters: dict[str, Any] | None = None
    created_by: int | None = None


@dataclass
class UpdateStrategyCommand:
    """更新策略命令"""

    strategy_id: int
    name: str | None = None
    code: str | None = None
    parameters: dict[str, Any] | None = None


@dataclass
class ActivateStrategyCommand:
    """激活策略命令"""

    strategy_id: int


@dataclass
class PauseStrategyCommand:
    """暂停策略命令"""

    strategy_id: int
    reason: str | None = None


@dataclass
class ArchiveStrategyCommand:
    """归档策略命令"""

    strategy_id: int


@dataclass
class RunBacktestCommand:
    """运行回测命令"""

    strategy_id: int
    start_date: date
    end_date: date
    initial_capital: float = 1000000.0
    commission_rate: float = 0.0003
