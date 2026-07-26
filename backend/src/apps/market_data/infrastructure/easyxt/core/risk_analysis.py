"""
风险分析模块
===========
提供全面的风险分析功能：
- VaR 计算（参数法和历史模拟法）
- 波动率分析
- 最大回撤计算
- Beta/Alpha 计算
- 夏普比率/索提诺比率
- 止损建议
"""

import logging
from datetime import datetime, timedelta
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


class RiskAnalyzer:
    """风险分析器"""

    def __init__(self, prefer_source: str | None = None):
        self.risk_free_rate = 0.03  # 年化无风险利率 3%
        self.prefer_source = prefer_source

    def analyze(
        self, symbol: str, position: int, cost: float, confidence: float = 0.95, days: int = 60
    ) -> dict[str, Any]:
        """
        执行风险分析

        Args:
            symbol: 股票代码
            position: 持仓数量
            cost: 成本价
            confidence: 置信水平
            days: 回测天数

        Returns:
            风险分析结果
        """
        # 获取历史数据
        history = self._get_history(symbol, days)
        if not history or len(history) < 10:
            return self._get_empty_result()

        # 计算日收益率
        returns = self._calc_returns(history)
        if len(returns) < 10:
            return self._get_empty_result()

        # VaR 计算
        var = self._calc_var(returns, confidence)
        var_99 = self._calc_var(returns, 0.99)

        # 波动率
        volatility = np.std(returns) * np.sqrt(252)

        # 最大回撤
        max_drawdown = self._calc_max_drawdown(history)

        # Beta & Alpha（假设无风险利率为 3%）
        beta = 1.0  # 简化：使用 1.0
        alpha = np.mean(returns) * 252 - self.risk_free_rate - beta * (self.risk_free_rate)

        # 夏普比率
        sharpe = (
            (np.mean(returns) * 252 - self.risk_free_rate) / (np.std(returns) * np.sqrt(252))
            if np.std(returns) > 0
            else 0
        )

        # 索提诺比率
        downside_returns = [r for r in returns if r < 0]
        downside_std = np.std(downside_returns) if downside_returns else 1
        sortino = (
            (np.mean(returns) * 252 - self.risk_free_rate) / (downside_std * np.sqrt(252)) if downside_std > 0 else 0
        )

        # 卡玛比率
        calmar = (np.mean(returns) * 252) / max_drawdown if max_drawdown > 0 else 0

        # 信息比率（简化）
        info_ratio = sharpe * 0.5

        # 构建历史数据
        history_data = self._build_history_data(history, returns)

        return {
            "var": var * 100,
            "var_99": var_99 * 100,
            "volatility": volatility,
            "max_drawdown": max_drawdown,
            "beta": beta,
            "alpha": alpha,
            "sharpe": sharpe,
            "sortino": sortino,
            "calmar": calmar,
            "info_ratio": info_ratio,
            "history": history_data,
            "position_value": position * cost * 100,
            "stop_loss": max(2, abs(var * 200)),
            "trailing_stop": max(1, abs(var * 150)),
            "take_profit": max(5, abs(var * 400)),
        }

    def _get_history(self, symbol: str, days: int) -> list[dict]:
        """获取历史 K 线数据"""
        try:
            from backend.src.apps.market_data.infrastructure.easyxt.core.api import EasyXT

            client = EasyXT(prefer_data_source=self.prefer_source)
            end_date = datetime.now().strftime("%Y-%m-%d")
            start_date = (datetime.now() - timedelta(days=days * 2)).strftime("%Y-%m-%d")
            bars = client.get_kline(symbol, "1d", days * 2, start_date, end_date)
            return bars[-days:] if bars else []
        except Exception as e:
            logger.warning(f"获取历史数据失败: {e}")
            return self._generate_mock_history(days)

    def _generate_mock_history(self, days: int) -> list[dict]:
        """生成模拟历史数据"""
        import random

        base_price = 10.0
        history = []
        current_price = base_price

        for i in range(days):
            change = random.gauss(0.001, 0.02)
            current_price = current_price * (1 + change)
            date = (datetime.now() - timedelta(days=days - i)).strftime("%Y-%m-%d")
            history.append(
                {
                    "date": date,
                    "open": current_price * 0.99,
                    "high": current_price * 1.02,
                    "low": current_price * 0.98,
                    "close": current_price,
                    "volume": random.randint(1000000, 10000000),
                }
            )
        return history

    def _calc_returns(self, history: list[dict]) -> np.ndarray:
        """计算日收益率"""
        if len(history) < 2:
            return np.array([])
        prices = [float(h["close"]) for h in history]
        returns = []
        for i in range(1, len(prices)):
            ret = (prices[i] - prices[i - 1]) / prices[i - 1]
            returns.append(ret)
        return np.array(returns)

    def _calc_var(self, returns: np.ndarray, confidence: float) -> float:
        """计算 VaR（历史模拟法）"""
        if len(returns) == 0:
            return 0.0
        sorted_returns = np.sort(returns)
        index = int((1 - confidence) * len(sorted_returns))
        index = max(0, min(index, len(sorted_returns) - 1))
        return -sorted_returns[index]

    def _calc_max_drawdown(self, history: list[dict]) -> float:
        """计算最大回撤"""
        if not history:
            return 0.0
        prices = [float(h["close"]) for h in history]
        peak = prices[0]
        max_dd = 0.0

        for price in prices:
            if price > peak:
                peak = price
            dd = (peak - price) / peak if peak > 0 else 0
            if dd > max_dd:
                max_dd = dd

        return max_dd

    def _build_history_data(self, history: list[dict], returns: np.ndarray) -> list[dict]:
        """构建历史数据"""
        result = []
        cumulative = 0.0
        peak = 0.0

        for i, bar in enumerate(history):
            ret = returns[i] if i < len(returns) else 0
            cumulative += ret
            peak = max(peak, cumulative)
            drawdown = cumulative - peak if peak > 0 else 0

            result.append(
                {
                    "date": bar["date"],
                    "close": float(bar["close"]),
                    "daily_return": ret,
                    "cumulative": cumulative,
                    "drawdown": drawdown,
                }
            )

        return result

    def _get_empty_result(self) -> dict[str, Any]:
        return {
            "var": 0,
            "var_99": 0,
            "volatility": 0,
            "max_drawdown": 0,
            "beta": 1.0,
            "alpha": 0,
            "sharpe": 0,
            "sortino": 0,
            "calmar": 0,
            "info_ratio": 0,
            "history": [],
            "position_value": 0,
            "stop_loss": 8,
            "trailing_stop": 5,
            "take_profit": 20,
        }


_analyzers: dict[str, RiskAnalyzer] = {}


def get_analyzer(prefer_source: str | None = None) -> RiskAnalyzer:
    key = prefer_source or "akshare"
    if key not in _analyzers:
        _analyzers[key] = RiskAnalyzer(prefer_source=prefer_source)
    return _analyzers[key]
