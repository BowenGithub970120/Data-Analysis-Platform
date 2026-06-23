"""
BacktestRunner Protocol
=======================

回测引擎统一接口抽象层。
所有回测引擎适配器必须实现此 Protocol，以支持实验管道的多引擎切换。
"""

from typing import Protocol


class BacktestRunner(Protocol):
    """回测引擎统一接口 Protocol

    实现 BacktestRunner 的类需提供 run_strategy_snapshot 方法，
    接收策略快照字典和日期范围，返回标准化回测结果字典。

    标准化结果字典格式：
    {
        "total_return": float,
        "annual_return": float,
        "sharpe_ratio": float,
        "max_drawdown": float,
        "win_rate": float,
        "profit_loss_ratio": float,
        "total_trades": int,
        "final_value": float,
        "equity_curve": list[float],
        "trades": list[dict],
    }
    """

    def run_strategy_snapshot(
        self,
        snapshot: dict,
        start_date: str,
        end_date: str,
    ) -> dict: ...
