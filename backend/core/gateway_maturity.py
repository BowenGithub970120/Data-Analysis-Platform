"""Gateway 实盘门槛校验

在策略接入实盘 Gateway 之前，校验策略是否满足成熟度要求。
"""

import logging
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)


class StrategyMaturityError(Exception):
    """策略成熟度不足异常"""

    def __init__(self, strategy_id: int, current_status: str, required_status: str, message: str = ""):
        self.strategy_id = strategy_id
        self.current_status = current_status
        self.required_status = required_status
        self.message = message or (
            f"策略 {strategy_id} 当前状态为 {current_status}，需要达到 {required_status} 才能接入实盘"
        )
        super().__init__(self.message)


@dataclass
class MaturityCheckResult:
    """成熟度检查结果"""

    is_valid: bool
    strategy_id: int
    current_status: str | None = None
    required_status: str | None = None
    message: str = ""
    backtest_metrics: dict[str, Any] | None = None


class GatewayMaturityValidator:
    """
    Gateway 实盘门槛校验器

    校验策略是否满足以下成熟度要求：
    1. 策略状态必须为 LIVE_READY 或 ACTIVE
    2. 必须完成过回测（backtest_metrics 存在）
    3. 回测指标需满足最低要求：
       - Sharpe > 1.0
       - 最大回撤 < 20%
       - 胜率 > 40%（可选）
    """

    # 最低回测指标要求
    MIN_SHARPE = 1.0
    MAX_DRAWDOWN = -0.2
    MIN_WIN_RATE = 0.4

    def __init__(self, strategy_repo: Any = None):
        """
        初始化校验器

        Args:
            strategy_repo: 策略仓储（可选，用于获取策略详情）
        """
        self._strategy_repo = strategy_repo

    def check(self, strategy_id: int, strategy_status: str | None = None, **kwargs) -> MaturityCheckResult:
        """
        执行成熟度检查

        Args:
            strategy_id: 策略ID
            strategy_status: 策略状态（如果未传入，使用 strategy_repo 查询）
            **kwargs: 其他策略参数（如 backtest_metrics）

        Returns:
            MaturityCheckResult: 检查结果
        """
        try:
            # 获取策略状态
            if strategy_status is None:
                strategy_status = self._get_strategy_status(strategy_id)

            # 检查 1: 状态检查
            if strategy_status not in ("live_ready", "active", "paper"):
                return MaturityCheckResult(
                    is_valid=False,
                    strategy_id=strategy_id,
                    current_status=strategy_status,
                    required_status="live_ready",
                    message=f"策略状态为 {strategy_status}，需要达到 live_ready 才能接入实盘",
                )

            # 检查 2: 回测指标检查
            backtest_metrics = kwargs.get("backtest_metrics") or kwargs.get("parameters", {}).get("backtest_metrics")

            if not backtest_metrics:
                # 如果没有回测指标，检查是否有足够的历史记录
                return MaturityCheckResult(
                    is_valid=False,
                    strategy_id=strategy_id,
                    current_status=strategy_status,
                    required_status="已通过回测",
                    message="策略尚未完成回测，无法接入实盘",
                )

            # 检查 Sharpe 比率
            sharpe = backtest_metrics.get("sharpe", 0)
            if sharpe < self.MIN_SHARPE:
                return MaturityCheckResult(
                    is_valid=False,
                    strategy_id=strategy_id,
                    current_status=strategy_status,
                    message=f"Sharpe 比率 {sharpe:.2f} 低于最低要求 {self.MIN_SHARPE:.2f}",
                    backtest_metrics=backtest_metrics,
                )

            # 检查最大回撤（回撤存储为负数，如 -0.15 表示 -15%）
            max_drawdown = backtest_metrics.get("max_drawdown", 0)
            if max_drawdown < self.MAX_DRAWDOWN:  # -0.15 < -0.20 为 True（回撤过大）
                return MaturityCheckResult(
                    is_valid=False,
                    strategy_id=strategy_id,
                    current_status=strategy_status,
                    message=f"最大回撤 {max_drawdown:.2%} 超过限制 {self.MAX_DRAWDOWN:.2%}",
                    backtest_metrics=backtest_metrics,
                )

            # 检查胜率（可选，更严格的要求）
            win_rate = backtest_metrics.get("win_rate")
            if win_rate is not None and win_rate < self.MIN_WIN_RATE:
                return MaturityCheckResult(
                    is_valid=False,
                    strategy_id=strategy_id,
                    current_status=strategy_status,
                    message=f"胜率 {win_rate:.2%} 低于最低要求 {self.MIN_WIN_RATE:.2%}",
                    backtest_metrics=backtest_metrics,
                )

            # 所有检查通过
            return MaturityCheckResult(
                is_valid=True,
                strategy_id=strategy_id,
                current_status=strategy_status,
                message="策略满足实盘成熟度要求",
                backtest_metrics=backtest_metrics,
            )

        except Exception as e:
            logger.error(f"Error checking strategy maturity: {e}")
            return MaturityCheckResult(
                is_valid=False,
                strategy_id=strategy_id,
                message=f"成熟度检查失败: {e}",
            )

    def validate_or_raise(self, strategy_id: int, **kwargs) -> MaturityCheckResult:
        """
        校验策略成熟度，不满足则抛出异常

        Args:
            strategy_id: 策略ID
            **kwargs: 其他策略参数

        Raises:
            StrategyMaturityError: 策略成熟度不足
        """
        result = self.check(strategy_id, **kwargs)
        if not result.is_valid:
            raise StrategyMaturityError(
                strategy_id=strategy_id,
                current_status=result.current_status or "unknown",
                required_status=result.required_status or "live_ready",
                message=result.message,
            )
        return result

    def _get_strategy_status(self, strategy_id: int) -> str | None:
        """从仓储获取策略状态"""
        if self._strategy_repo is None:
            return None
        try:
            # 尝试从仓储获取
            if hasattr(self._strategy_repo, "get_by_id"):
                strategy = self._strategy_repo.get_by_id(strategy_id)
                if strategy:
                    return getattr(strategy, "status", None)
            elif hasattr(self._strategy_repo, "find_by_id"):
                strategy = self._strategy_repo.find_by_id(strategy_id)
                if strategy:
                    return getattr(strategy, "status", None)
        except Exception as e:
            logger.warning(f"Failed to get strategy status: {e}")
        return None


# 全局校验器实例
_validator: GatewayMaturityValidator | None = None


def get_maturity_validator() -> GatewayMaturityValidator:
    """获取全局成熟度校验器"""
    global _validator
    if _validator is None:
        _validator = GatewayMaturityValidator()
    return _validator


def validate_strategy_for_live(strategy_id: int, **kwargs) -> MaturityCheckResult:
    """
    快捷函数：校验策略是否满足实盘要求

    Example:
        >>> result = validate_strategy_for_live(123, strategy_status="pass")
        >>> if not result.is_valid:
        ...     raise StrategyMaturityError(result.strategy_id, result.current_status, result.required_status)
    """
    return get_maturity_validator().check(strategy_id, **kwargs)
