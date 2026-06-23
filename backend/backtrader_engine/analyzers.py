"""
Backtrader 分析器
=================
提供绩效分析功能。

Author: AI Assistant
"""

from dataclasses import dataclass
from typing import Any

import backtrader as bt


@dataclass
class PerformanceMetrics:
    """绩效指标数据类"""

    # 收益率
    total_return: float = 0.0  # 总收益率
    annual_return: float = 0.0  # 年化收益率

    # 风险指标
    sharpe_ratio: float = 0.0  # 夏普比率
    max_drawdown: float = 0.0  # 最大回撤
    max_drawdown_pct: float = 0.0  # 最大回撤百分比
    max_drawdown_duration: int = 0  # 最大回撤持续天数
    volatility: float = 0.0  # 年化波动率

    # 交易统计
    total_trades: int = 0  # 总交易次数
    profit_trades: int = 0  # 盈利次数
    loss_trades: int = 0  # 亏损次数
    win_rate: float = 0.0  # 胜率
    avg_profit: float = 0.0  # 平均盈利
    avg_loss: float = 0.0  # 平均亏损
    profit_loss_ratio: float = 0.0  # 盈亏比
    avg_holding_days: float = 0.0  # 平均持仓天数

    # 资金
    initial_capital: float = 0.0  # 初始资金
    final_value: float = 0.0  # 最终价值

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "total_return": f"{self.total_return * 100:.2f}%",
            "annual_return": f"{self.annual_return * 100:.2f}%",
            "sharpe_ratio": f"{self.sharpe_ratio:.2f}",
            "max_drawdown": f"{self.max_drawdown_pct:.2f}%",
            "max_drawdown_duration": self.max_drawdown_duration,
            "volatility": f"{self.volatility * 100:.2f}%",
            "total_trades": self.total_trades,
            "win_rate": f"{self.win_rate * 100:.2f}%",
            "profit_loss_ratio": f"{self.profit_loss_ratio:.2f}",
            "avg_holding_days": f"{self.avg_holding_days:.1f}",
            "final_value": f"¥{self.final_value:,.2f}",
        }


class PerformanceAnalyzer:
    """
    绩效分析器

    从 Backtrader 回测结果中提取和计算绩效指标。
    """

    def __init__(self, cerebro, strategy_instance):
        """
        初始化分析器

        Args:
            cerebro: Backtrader Cerebro 实例
            strategy_instance: 策略实例
        """
        self.cerebro = cerebro
        self.strategy = strategy_instance

    def analyze(
        self,
        initial_capital: float,
        final_value: float,
        trades: list[dict],
        equity_curve: list[dict],
    ) -> PerformanceMetrics:
        """
        分析绩效

        Args:
            initial_capital: 初始资金
            final_value: 最终价值
            trades: 交易记录列表
            equity_curve: 权益曲线

        Returns:
            PerformanceMetrics
        """
        metrics = PerformanceMetrics()

        # 基本信息
        metrics.initial_capital = initial_capital
        metrics.final_value = final_value

        # 计算收益率
        metrics.total_return = (final_value - initial_capital) / initial_capital if initial_capital > 0 else 0

        # 计算年化收益率
        if len(equity_curve) > 1:
            num_days = len(equity_curve)
            years = num_days / 252
            if years > 0:
                metrics.annual_return = (1 + metrics.total_return) ** (1 / years) - 1

        # 计算夏普比率
        metrics.sharpe_ratio = self._calculate_sharpe_ratio(equity_curve)

        # 计算波动率
        metrics.volatility = self._calculate_volatility(equity_curve)

        # 计算回撤
        dd, dd_pct, dd_duration = self._calculate_drawdown(equity_curve)
        metrics.max_drawdown = dd
        metrics.max_drawdown_pct = dd_pct
        metrics.max_drawdown_duration = dd_duration

        # 计算交易统计
        self._calculate_trade_stats(trades, metrics)

        return metrics

    def _calculate_sharpe_ratio(self, equity_curve: list[dict], risk_free_rate: float = 0.03) -> float:
        """计算夏普比率"""
        if len(equity_curve) < 2:
            return 0.0

        # 计算日收益率
        returns = []
        for i in range(1, len(equity_curve)):
            prev_value = equity_curve[i - 1].get("value")
            curr_value = equity_curve[i].get("value")
            if prev_value is not None and curr_value is not None and prev_value > 0:
                daily_return = (curr_value - prev_value) / prev_value
                returns.append(daily_return)

        if not returns:
            return 0.0

        import numpy as np

        # 年化
        mean_return = np.mean(returns)
        std_return = np.std(returns)

        if std_return == 0:
            return 0.0

        annual_return = mean_return * 252
        annual_std = std_return * np.sqrt(252)

        sharpe = (annual_return - risk_free_rate) / annual_std

        return round(sharpe, 2)

    def _calculate_volatility(self, equity_curve: list[dict]) -> float:
        """计算年化波动率"""
        if len(equity_curve) < 2:
            return 0.0

        returns = []
        for i in range(1, len(equity_curve)):
            prev_value = equity_curve[i - 1].get("value")
            curr_value = equity_curve[i].get("value")
            if prev_value is not None and curr_value is not None and prev_value > 0:
                daily_return = (curr_value - prev_value) / prev_value
                returns.append(daily_return)

        if not returns:
            return 0.0

        import numpy as np

        daily_std = np.std(returns)
        annual_volatility = daily_std * np.sqrt(252)

        return round(annual_volatility, 4)

    def _calculate_drawdown(self, equity_curve: list[dict]) -> tuple:
        """
        计算最大回撤

        Returns:
            (max_drawdown, max_drawdown_pct, max_drawdown_duration)
        """
        if not equity_curve:
            return 0.0, 0.0, 0

        peak = equity_curve[0].get("value", 0)
        if peak is None:
            peak = 0.0
        max_drawdown = 0.0
        max_drawdown_pct = 0.0
        max_duration = 0

        current_duration = 0
        in_drawdown = False

        for _i, point in enumerate(equity_curve):
            value = point.get("value")
            if value is None:
                continue

            if value > peak:
                peak = value
                if in_drawdown:
                    in_drawdown = False
                    current_duration = 0
            else:
                if not in_drawdown:
                    in_drawdown = True

                current_duration += 1
                drawdown = peak - value
                drawdown_pct = (peak - value) / peak * 100 if peak > 0 else 0

                if drawdown > max_drawdown:
                    max_drawdown = drawdown
                    max_drawdown_pct = drawdown_pct
                    max_duration = current_duration

        return max_drawdown, max_drawdown_pct, max_duration

    def _calculate_trade_stats(self, trades: list[dict], metrics: PerformanceMetrics):
        """计算交易统计"""
        if not trades:
            return

        # 统计买卖对
        buy_trades = []
        sell_trades = []

        for trade in trades:
            if trade["side"] == "buy":
                buy_trades.append(trade)
            elif trade["side"] == "sell":
                sell_trades.append(trade)

        # 配对计算盈亏
        profits = []
        losses = []
        holding_days_list = []

        for i in range(min(len(buy_trades), len(sell_trades))):
            buy_trades[i]
            sell = sell_trades[i]

            pnl = sell.get("pnl", 0)
            if pnl > 0:
                profits.append(pnl)
                metrics.profit_trades += 1
            elif pnl < 0:
                losses.append(abs(pnl))
                metrics.loss_trades += 1

            # 持仓天数
            if "holding_days" in sell:
                holding_days_list.append(sell["holding_days"])

        metrics.total_trades = len(profits) + len(losses)

        # 胜率
        if metrics.total_trades > 0:
            metrics.win_rate = metrics.profit_trades / metrics.total_trades

        # 平均盈利/亏损
        metrics.avg_profit = sum(profits) / len(profits) if profits else 0
        metrics.avg_loss = sum(losses) / len(losses) if losses else 0

        # 盈亏比
        if metrics.avg_loss > 0:
            metrics.profit_loss_ratio = metrics.avg_profit / metrics.avg_loss

        # 平均持仓天数
        if holding_days_list:
            metrics.avg_holding_days = sum(holding_days_list) / len(holding_days_list)


def create_analyzer() -> type:
    """
    创建 Backtrader 分析器组合

    Returns:
        分析器元组
    """

    analyzers = (
        bt.analyzers.SharpeRatio,
        bt.analyzers.DrawDown,
        bt.analyzers.Returns,
        bt.analyzers.TradeAnalyzer,
        bt.analyzers.Value,
        bt.analyzers.GrossLeverage,
    )

    return analyzers
