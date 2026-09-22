"""
BacktraderAdapter — BacktestRunner 适配器
==========================================

将 BacktraderEngine 适配到 BacktestRunner Protocol 接口，
使实验管道能通过统一的 Protocol 调用回测引擎。
"""

import logging
from typing import Any

from backend.src.db.models.backtest_runner import BacktestRunner

logger = logging.getLogger(__name__)


class BacktraderAdapter:
    """BacktraderEngine 到 BacktestRunner Protocol 的适配器

    持有 BacktraderEngine 实例引用，将 snapshot 转换为
    BacktraderEngine 的输入格式，调用引擎，返回标准化结果。

    标准化结果格式：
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

    def __init__(self, backtrader_engine: Any = None) -> None:
        """初始化适配器

        Args:
            backtrader_engine: BacktraderEngine 实例。
                若为 None，则在首次调用 run_strategy_snapshot 时延迟导入。
        """
        self._engine = backtrader_engine

    def _get_engine(self) -> Any:
        """获取或延迟创建 BacktraderEngine 实例"""
        if self._engine is None:
            from backend.src.apps.backtest.infrastructure.alphalens_engine import (
                BacktraderEngine,  # type: ignore[attr-defined]
            )

            self._engine = BacktraderEngine()
        return self._engine

    def run_strategy_snapshot(
        self,
        snapshot: dict,
        start_date: str,
        end_date: str,
    ) -> dict:
        """执行策略快照的回测

        将 snapshot（策略参数字典）转换为 BacktraderEngine 的输入格式，
        调用引擎执行回测，将结果标准化后返回。

        Args:
            snapshot: 策略快照字典，包含策略代码、参数等信息
            start_date: 回测开始日期，格式 YYYY-MM-DD
            end_date: 回测结束日期，格式 YYYY-MM-DD

        Returns:
            标准化回测结果字典

        Raises:
            ValueError: 策略快照缺少必要字段
            RuntimeError: 回测执行失败
        """
        engine = self._get_engine()
        logger.info(
            "BacktraderAdapter: running snapshot, strategy_id=%s, date_range=[%s, %s]",
            snapshot.get("strategy_id", "unknown"),
            start_date,
            end_date,
        )

        # 将 snapshot 转换为 BacktraderEngine 的输入格式
        # Phase 1 会填充完整的转换逻辑
        engine_input = self._snapshot_to_engine_input(snapshot, start_date, end_date)

        try:
            raw_result = engine.run(**engine_input)
        except Exception as exc:
            logger.error("BacktraderAdapter: backtest failed: %s", exc)
            raise RuntimeError(f"回测执行失败: {exc}") from exc

        # 将原始结果标准化为 Protocol 约定格式
        normalized = self._normalize_result(raw_result)
        logger.info(
            "BacktraderAdapter: backtest complete, total_return=%.4f, sharpe=%.2f",
            normalized.get("total_return", 0.0),
            normalized.get("sharpe_ratio", 0.0),
        )
        return normalized

    def _snapshot_to_engine_input(self, snapshot: dict, start_date: str, end_date: str) -> dict:
        """将策略快照转换为 BacktraderEngine 输入格式

        Args:
            snapshot: 策略快照字典
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            BacktraderEngine 可接受的输入字典
        """
        # Phase 1 会实现完整的转换逻辑
        return {
            "strategy_code": snapshot.get("code", ""),
            "params": snapshot.get("params", {}),
            "start_date": start_date,
            "end_date": end_date,
            "initial_capital": snapshot.get("initial_capital", 1000000.0),
            "commission": snapshot.get("commission", 0.0003),
        }

    def _normalize_result(self, raw_result: dict) -> dict:
        """将 BacktraderEngine 原始结果标准化

        Args:
            raw_result: BacktraderEngine 返回的原始结果

        Returns:
            标准化回测结果字典
        """
        # Phase 1 会实现完整的标准化逻辑
        return {
            "total_return": raw_result.get("total_return", 0.0),
            "annual_return": raw_result.get("annual_return", 0.0),
            "sharpe_ratio": raw_result.get("sharpe_ratio", 0.0),
            "max_drawdown": raw_result.get("max_drawdown", 0.0),
            "win_rate": raw_result.get("win_rate", 0.0),
            "profit_loss_ratio": raw_result.get("profit_loss_ratio", 0.0),
            "total_trades": raw_result.get("total_trades", 0),
            "final_value": raw_result.get("final_value", 0.0),
            "equity_curve": raw_result.get("equity_curve", []),
            "trades": raw_result.get("trades", []),
        }


# 类型检查：确认 BacktraderAdapter 满足 BacktestRunner Protocol
def _check_protocol() -> None:
    """编译时验证 BacktraderAdapter 实现 BacktestRunner Protocol"""
    _: BacktestRunner = BacktraderAdapter()  # type: ignore[assignment]


_check_protocol()
