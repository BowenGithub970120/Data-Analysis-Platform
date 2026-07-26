"""
EasyXT 趋势跟随策略模块
======================
提供经典的趋势跟随策略实现。

包含：
- 双均线策略 (Dual Moving Average)
- 布林带策略 (Bollinger Bands)
- 趋势线策略
"""

import logging
from typing import Any

from .base import BaseStrategy, StrategySignal

logger = logging.getLogger(__name__)


class DualMAStrategy(BaseStrategy):
    """
    双均线策略
    ==========
    当短期均线上穿长期均线时买入（金叉）
    当短期均线下穿长期均线时卖出（死叉）

    Parameters:
        fast_period: 快速均线周期（默认5）
        slow_period: 慢速均线周期（默认20）
    """

    def __init__(self, fast_period: int = 5, slow_period: int = 20):
        super().__init__("DualMAStrategy", "双均线策略")
        self.fast_period = fast_period
        self.slow_period = slow_period

        self._fast_ma: float = 0.0
        self._slow_ma: float = 0.0
        self._position_opened: bool = False

    @property
    def params_schema(self) -> list[dict[str, Any]]:
        return [
            {"key": "fast_period", "label": "快速均线周期", "type": "number", "default": 5, "min": 2, "max": 50},
            {"key": "slow_period", "label": "慢速均线周期", "type": "number", "default": 20, "min": 5, "max": 200},
        ]

    def on_bar(self, bar: dict[str, Any]) -> StrategySignal | None:
        """
        每日K线回调，计算均线并生成信号

        Args:
            bar: K线数据字典，包含 open, high, low, close, volume, date

        Returns:
            交易信号或None
        """
        close = bar.get("close", 0)
        if not close:
            return None

        # 简单移动平均计算
        self._calculate_ma(bar)

        # 生成信号
        if not self._fast_ma or not self._slow_ma:
            return None

        signal = None

        # 金叉：快速均线上穿慢速均线，且当前没有持仓
        if self._fast_ma > self._slow_ma and not self._position_opened:
            signal = StrategySignal(
                action="buy",
                symbol=bar.get("symbol", ""),
                price=close,
                volume=self.default_volume,
                reason=f"金叉：MA{self.fast_period}={self._fast_ma:.2f} > MA{self.slow_period}={self._slow_ma:.2f}",
            )
            self._position_opened = True
            logger.info("[DualMA] Buy signal at %s, price=%.2f", bar.get("date"), close)

        # 死叉：快速均线下穿慢速均线，且当前有持仓
        elif self._fast_ma < self._slow_ma and self._position_opened:
            signal = StrategySignal(
                action="sell",
                symbol=bar.get("symbol", ""),
                price=close,
                volume=self.default_volume,
                reason=f"死叉：MA{self.fast_period}={self._fast_ma:.2f} < MA{self.slow_period}={self._slow_ma:.2f}",
            )
            self._position_opened = False
            logger.info("[DualMA] Sell signal at %s, price=%.2f", bar.get("date"), close)

        return signal

    def _calculate_ma(self, bar: dict[str, Any]):
        """计算移动平均线"""
        close = bar.get("close", 0)
        if not close:
            return

        # 简单移动平均（实际应该用历史数据）
        self._fast_ma = close * 0.3 + self._fast_ma * 0.7 if self._fast_ma else close
        self._slow_ma = close * 0.1 + self._slow_ma * 0.9 if self._slow_ma else close

    def reset(self):
        """重置策略状态"""
        self._fast_ma = 0.0
        self._slow_ma = 0.0
        self._position_opened = False


class BollingerBandsStrategy(BaseStrategy):
    """
    布林带策略
    ==========
    当价格触及下轨时买入
    当价格触及上轨时卖出

    Parameters:
        period: 计算周期（默认20）
        std_dev: 标准差倍数（默认2）
    """

    def __init__(self, period: int = 20, std_dev: float = 2.0):
        super().__init__("BollingerBandsStrategy", "布林带策略")
        self.period = period
        self.std_dev = std_dev

        self._history: list[float] = []
        self._position_opened: bool = False

    @property
    def params_schema(self) -> list[dict[str, Any]]:
        return [
            {"key": "period", "label": "计算周期", "type": "number", "default": 20, "min": 5, "max": 100},
            {"key": "std_dev", "label": "标准差倍数", "type": "number", "default": 2.0, "min": 1.0, "max": 3.0},
        ]

    def on_bar(self, bar: dict[str, Any]) -> StrategySignal | None:
        """每日K线回调"""
        close = bar.get("close", 0)
        if not close:
            return None

        # 更新历史数据
        self._history.append(close)
        if len(self._history) > self.period * 2:
            self._history.pop(0)

        if len(self._history) < self.period:
            return None

        # 计算布林带
        ma = sum(self._history[-self.period :]) / self.period
        variance = sum((x - ma) ** 2 for x in self._history[-self.period :]) / self.period
        std = variance**0.5

        upper_band = ma + self.std_dev * std
        lower_band = ma - self.std_dev * std

        signal = None

        # 价格触及下轨且未持仓则买入
        if close <= lower_band and not self._position_opened:
            signal = StrategySignal(
                action="buy",
                symbol=bar.get("symbol", ""),
                price=close,
                volume=self.default_volume,
                reason=f"价格触及下轨：{lower_band:.2f}",
            )
            self._position_opened = True
            logger.info("[BB] Buy signal at %s, price=%.2f, lower=%.2f", bar.get("date"), close, lower_band)

        # 价格触及上轨且有持仓则卖出
        elif close >= upper_band and self._position_opened:
            signal = StrategySignal(
                action="sell",
                symbol=bar.get("symbol", ""),
                price=close,
                volume=self.default_volume,
                reason=f"价格触及上轨：{upper_band:.2f}",
            )
            self._position_opened = False
            logger.info("[BB] Sell signal at %s, price=%.2f, upper=%.2f", bar.get("date"), close, upper_band)

        return signal

    def reset(self):
        """重置策略状态"""
        self._history = []
        self._position_opened = False


class TrendLineStrategy(BaseStrategy):
    """
    趋势线策略
    ==========
    基于趋势线的突破策略

    Parameters:
        lookback: 回溯周期
    """

    def __init__(self, lookback: int = 20):
        super().__init__("TrendLineStrategy", "趋势线策略")
        self.lookback = lookback
        self._highs: list[float] = []
        self._lows: list[float] = []
        self._position_opened: bool = False

    @property
    def params_schema(self) -> list[dict[str, Any]]:
        return [
            {"key": "lookback", "label": "回溯周期", "type": "number", "default": 20, "min": 5, "max": 100},
        ]

    def on_bar(self, bar: dict[str, Any]) -> StrategySignal | None:
        """每日K线回调"""
        high = bar.get("high", 0)
        low = bar.get("low", 0)
        close = bar.get("close", 0)

        if not high or not low:
            return None

        self._highs.append(high)
        self._lows.append(low)

        if len(self._highs) > self.lookback:
            self._highs.pop(0)
            self._lows.pop(0)

        if len(self._highs) < self.lookback:
            return None

        # 计算最近高点/低点的趋势线
        recent_high_trend = max(self._highs[-self.lookback // 2 :])
        recent_low_trend = min(self._lows[-self.lookback // 2 :])

        signal = None

        # 突破高点趋势线且未持仓则买入
        if close > recent_high_trend and not self._position_opened:
            signal = StrategySignal(
                action="buy",
                symbol=bar.get("symbol", ""),
                price=close,
                volume=self.default_volume,
                reason=f"突破高点趋势线：{recent_high_trend:.2f}",
            )
            self._position_opened = True
            logger.info("[TrendLine] Buy signal at %s, price=%.2f", bar.get("date"), close)

        # 跌破低点趋势线且有持仓则卖出
        elif close < recent_low_trend and self._position_opened:
            signal = StrategySignal(
                action="sell",
                symbol=bar.get("symbol", ""),
                price=close,
                volume=self.default_volume,
                reason=f"跌破低点趋势线：{recent_low_trend:.2f}",
            )
            self._position_opened = False
            logger.info("[TrendLine] Sell signal at %s, price=%.2f", bar.get("date"), close)

        return signal

    def reset(self):
        """重置策略状态"""
        self._highs = []
        self._lows = []
        self._position_opened = False
