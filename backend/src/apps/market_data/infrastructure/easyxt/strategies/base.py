"""
策略基类
========
提供实盘策略的通用基类和接口规范。

继承自回测框架的 BaseStrategy，扩展实盘所需的功能。
"""

import logging
from collections.abc import Callable
from datetime import datetime
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class StrategyStatus(Enum):
    """策略状态枚举"""

    IDLE = "idle"  # 空闲/未启动
    RUNNING = "running"  # 运行中
    PAUSED = "paused"  # 暂停
    STOPPED = "stopped"  # 已停止
    ERROR = "error"  # 错误状态


class StrategySignal:
    """
    策略信号

    用于在回测中传递买卖信号。
    """

    def __init__(
        self,
        action: str,  # "buy" 或 "sell"
        symbol: str,
        price: float,
        volume: int,
        reason: str = "",
    ):
        self.action = action  # "buy" | "sell"
        self.symbol = symbol
        self.price = price
        self.volume = volume
        self.reason = reason
        self.timestamp = datetime.now()

    def __repr__(self):
        return f"Signal({self.action} {self.symbol} {self.volume}@{self.price})"


class BaseStrategy:
    """
    实盘策略基类。

    提供统一的策略生命周期管理和事件回调机制。
    子类需要实现 `on_bar` 和 `on_start` 方法。

    Examples:
        class MyStrategy(BaseStrategy):
            def on_start(self):
                self.symbols = ["000001.SZ", "600036.SH"]
                self.params = {"threshold": 0.05}

            def on_bar(self, bar: dict):
                if bar["pct_change"] > self.params["threshold"]:
                    self.buy(bar["symbol"], volume=100)

        strategy = MyStrategy(name="MyStrategy")
        strategy.start()
    """

    def __init__(
        self,
        name: str = "BaseStrategy",
        symbols: list[str] | None = None,
        params: dict[str, Any] | None = None,
    ):
        """
        Args:
            name:     策略名称
            symbols:  标的列表
            params:   策略参数
        """
        self.name = name
        self.symbols = symbols or []
        self.params = params or {}
        self._status = StrategyStatus.IDLE
        self._positions: dict[str, int] = {}  # symbol -> volume
        self._entry_prices: dict[str, float] = {}  # symbol -> entry price
        self._callbacks: dict[str, Callable] = {}
        self._context: dict[str, Any] = {}  # 策略运行时上下文

    # ── 属性 ─────────────────────────────────────────────────────────────────

    @property
    def status(self) -> StrategyStatus:
        """当前策略状态"""
        return self._status

    @property
    def positions(self) -> dict[str, int]:
        """当前持仓"""
        return self._positions.copy()

    @property
    def context(self) -> dict[str, Any]:
        """策略上下文（可用于存储中间计算结果）"""
        return self._context

    # ── 生命周期 ─────────────────────────────────────────────────────────────

    def on_start(self):
        """
        策略启动时调用。

        在此处初始化策略所需的数据、指标、订阅等。
        子类必须实现此方法。
        """
        raise NotImplementedError("子类必须实现 on_start 方法")

    def on_bar(self, bar: dict):
        """
        每收到一根 K 线时调用。

        Args:
            bar: K 线数据 dict，包含 symbol, date, open, high, low, close, volume 等字段
        """
        raise NotImplementedError("子类必须实现 on_bar 方法")

    def on_stop(self):
        """
        策略停止时调用。

        在此处清理资源、取消订阅等。
        """
        logger.info("[%s] 策略停止", self.name)

    # ── 交易操作 ─────────────────────────────────────────────────────────────

    def buy(self, symbol: str, volume: int, price: float = 0.0, order_type: str = "MARKET") -> int | None:
        """
        买入（委托）。

        Args:
            symbol:     股票代码
            volume:     数量
            price:      价格（市价时忽略）
            order_type: 订单类型 "LIMIT" | "MARKET"

        Returns:
            order_id，失败返回 None
        """
        if self._status != StrategyStatus.RUNNING:
            logger.warning("[%s] 策略未运行，忽略买入请求", self.name)
            return None
        if "on_order" in self._callbacks:
            return self._callbacks["on_order"]("BUY", symbol, volume, price, order_type)
        logger.info("[%s] 买入信号: %s %d @ %.2f", self.name, symbol, volume, price)
        return None

    def sell(self, symbol: str, volume: int, price: float = 0.0, order_type: str = "MARKET") -> int | None:
        """卖出（委托）"""
        if self._status != StrategyStatus.RUNNING:
            logger.warning("[%s] 策略未运行，忽略卖出请求", self.name)
            return None
        if "on_order" in self._callbacks:
            return self._callbacks["on_order"]("SELL", symbol, volume, price, order_type)
        logger.info("[%s] 卖出信号: %s %d @ %.2f", self.name, symbol, volume, price)
        return None

    def sell_all(self, symbol: str, order_type: str = "MARKET") -> int | None:
        """清仓"""
        volume = self._positions.get(symbol, 0)
        if volume > 0:
            return self.sell(symbol, volume, order_type=order_type)
        return None

    # ── 持仓管理 ─────────────────────────────────────────────────────────────

    def update_position(self, symbol: str, volume: int, entry_price: float = 0.0):
        """更新持仓记录（由外部回调调用）"""
        self._positions[symbol] = volume
        if volume > 0 and entry_price > 0:
            self._entry_prices[symbol] = entry_price

    def get_position(self, symbol: str) -> int:
        """获取指定标的持仓"""
        return self._positions.get(symbol, 0)

    def get_entry_price(self, symbol: str) -> float:
        """获取指定标的入场价"""
        return self._entry_prices.get(symbol, 0.0)

    def get_profit(self, symbol: str, current_price: float) -> float:
        """计算指定标的盈亏"""
        entry = self._entry_prices.get(symbol, 0.0)
        if entry <= 0:
            return 0.0
        volume = self._positions.get(symbol, 0)
        return (current_price - entry) * volume

    def get_profit_ratio(self, symbol: str, current_price: float) -> float:
        """计算指定标的盈亏比例"""
        entry = self._entry_prices.get(symbol, 0.0)
        if entry <= 0:
            return 0.0
        return (current_price - entry) / entry

    # ── 状态控制 ─────────────────────────────────────────────────────────────

    def start(self):
        """启动策略"""
        if self._status == StrategyStatus.RUNNING:
            logger.warning("[%s] 策略已在运行中", self.name)
            return
        try:
            self.on_start()
            self._status = StrategyStatus.RUNNING
            logger.info("[%s] 策略已启动", self.name)
        except Exception as e:
            self._status = StrategyStatus.ERROR
            logger.error("[%s] 策略启动失败: %s", self.name, e)
            raise

    def pause(self):
        """暂停策略"""
        if self._status != StrategyStatus.RUNNING:
            return
        self._status = StrategyStatus.PAUSED
        logger.info("[%s] 策略已暂停", self.name)

    def resume(self):
        """恢复策略"""
        if self._status != StrategyStatus.PAUSED:
            return
        self._status = StrategyStatus.RUNNING
        logger.info("[%s] 策略已恢复", self.name)

    def stop(self):
        """停止策略"""
        self.on_stop()
        self._status = StrategyStatus.STOPPED
        logger.info("[%s] 策略已停止", self.name)

    # ── 回调设置 ─────────────────────────────────────────────────────────────

    def set_order_callback(self, callback: Callable):
        """设置订单回调函数"""
        self._callbacks["on_order"] = callback

    def set_data_callback(self, callback: Callable):
        """设置数据回调函数"""
        self._callbacks["on_data"] = callback

    # ── 信息输出 ─────────────────────────────────────────────────────────────

    def get_info(self) -> dict[str, Any]:
        """获取策略信息"""
        return {
            "name": self.name,
            "status": self._status.value,
            "symbols": self.symbols,
            "params": self.params,
            "positions": self._positions,
            "entry_prices": self._entry_prices,
        }

    def __repr__(self):
        return f"{self.__class__.__name__}(name={self.name!r}, status={self._status.value})"
