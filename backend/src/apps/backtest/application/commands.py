"""回测交易上下文 - 命令"""

from dataclasses import dataclass
from datetime import date


@dataclass
class CreateBacktestCommand:
    """创建回测命令"""

    strategy_id: int
    name: str
    start_date: date
    end_date: date
    initial_capital: float = 1000000.0
    commission: float = 0.0003


@dataclass
class RunBacktestCommand:
    """执行回测命令"""

    backtest_id: int


@dataclass
class CancelBacktestCommand:
    """取消回测命令"""

    backtest_id: int


@dataclass
class OptimizeBacktestCommand:
    """优化回测命令"""

    backtest_id: int
    param_grid: dict
    optimization_metric: str = "sharpe_ratio"
