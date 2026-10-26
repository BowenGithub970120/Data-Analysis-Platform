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
    """执行回测命令

    真实引擎（backtrader_engine）按**策略名**与**标的代码**解析输入，
    而聚合根只持有 strategy_id(int)。因此执行参数必须由调用方带齐，
    否则拒绝执行——**不再返回任何模拟结果**（ADR-055 / Q-P0.7）。
    """

    backtest_id: int
    symbol: str = ""
    strategy: str = ""
    period: str = "1d"
    data_source: str | None = None
    asset_type: str | None = None
    strategy_params: dict | None = None


@dataclass
class CancelBacktestCommand:
    """取消回测命令"""

    backtest_id: int


@dataclass
class OptimizeBacktestCommand:
    """优化回测命令（执行参数同 RunBacktestCommand，缺失即拒绝执行）"""

    backtest_id: int
    param_grid: dict
    optimization_metric: str = "sharpe_ratio"
    symbol: str = ""
    strategy: str = ""
    period: str = "1d"
    data_source: str | None = None
    asset_type: str | None = None
    strategy_params: dict | None = None
