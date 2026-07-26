"""
网格交易策略
============
实现经典网格交易算法，适合震荡市场。

策略原理：
- 将价格区间划分为 N 个网格
- 价格下跌时买入网格数量，上涨时卖出
- 自动低买高卖，赚取波动收益

Examples:
    from backend.src.apps.market_data.infrastructure.easyxt.strategies.grid_trading import GridTradingStrategy

    strategy = GridTradingStrategy(
        name="网格策略",
        symbol="511880.SH",  # 货币ETF，网格策略首选
        grid_count=10,
        grid_size=0.01,     # 1% 网格间距
        upper_price=1.10,
        lower_price=0.95,
        base_volume=100,
    )
    strategy.start()
"""

import logging
from typing import Any

from backend.src.apps.market_data.infrastructure.easyxt.strategies.base import BaseStrategy

logger = logging.getLogger(__name__)


class GridTradingStrategy(BaseStrategy):
    """
    网格交易策略。

    适用于震荡市场，通过低买高卖赚取波动收益。
    建议使用低费率、流动性好的标的（ETF/货币基金）。

    Params:
        symbol:       标的代码
        grid_count:   网格数量（默认 10）
        grid_size:    网格间距比例（默认 0.01 即 1%）
        upper_price:  价格上限
        lower_price:  价格下限
        base_volume:   基础交易量（默认 100）
        max_position:  最大持仓数量
    """

    def __init__(
        self,
        name: str = "GridTrading",
        symbol: str | None = None,
        grid_count: int = 10,
        grid_size: float = 0.01,
        upper_price: float = 0.0,
        lower_price: float = 0.0,
        base_volume: int = 100,
        max_position: int = 10000,
    ):
        params = {
            "grid_count": grid_count,
            "grid_size": grid_size,
            "upper_price": upper_price,
            "lower_price": lower_price,
            "base_volume": base_volume,
            "max_position": max_position,
        }
        super().__init__(name=name, symbols=[symbol] if symbol else [], params=params)

        self.symbol = symbol
        self.grid_count = grid_count
        self.grid_size = grid_size
        self.upper_price = upper_price
        self.lower_price = lower_price
        self.base_volume = base_volume
        self.max_position = max_position

        # 内部状态
        self._base_price: float | None = None
        self._grid_position: int = 0  # 当前网格持仓位置
        self._last_price: float | None = None
        self._total_profit: float = 0.0
        self._trade_count: int = 0

    def on_start(self):
        """初始化策略"""
        if not self.symbol:
            raise ValueError("必须指定标的代码")
        logger.info("[%s] 网格策略初始化:", self.name)
        logger.info("  - 网格数量: %d", self.grid_count)
        logger.info("  - 网格间距: %.2f%%", self.grid_size * 100)
        logger.info("  - 价格范围: %.4f ~ %.4f", self.lower_price, self.upper_price)
        logger.info("  - 基础交易量: %d", self.base_volume)

    def on_bar(self, bar: dict):
        """
        处理 K 线数据，执行网格交易逻辑。

        Args:
            bar: dict，包含 date, open, high, low, close, volume 等字段
        """
        if bar.get("symbol") != self.symbol:
            return

        price = float(bar.get("close", 0))
        if price <= 0:
            return

        # 初始化基准价格
        if self._base_price is None:
            if self.upper_price > 0 and self.lower_price > 0:
                self._base_price = (self.upper_price + self.lower_price) / 2
            else:
                self._base_price = price
                self.upper_price = price * (1 + self.grid_size * self.grid_count / 2)
                self.lower_price = price * (1 - self.grid_size * self.grid_count / 2)
            logger.info(
                "[%s] 基准价格: %.4f, 范围: %.4f ~ %.4f",
                self.name,
                self._base_price,
                self.lower_price,
                self.upper_price,
            )

        self._last_price = price

        # 检查价格是否在网格范围内
        if price < self.lower_price or price > self.upper_price:
            logger.warning(
                "[%s] 价格 %.4f 超出网格范围 [%.4f, %.4f]", self.name, price, self.lower_price, self.upper_price
            )
            return

        # 计算目标网格位置
        price_ratio = (price - self._base_price) / self._base_price
        target_grid = int(price_ratio / self.grid_size)

        # 限制网格范围
        target_grid = max(-self.grid_count, min(self.grid_count, target_grid))

        # 执行交易
        self._execute_grid_trade(target_grid, price)

    def _execute_grid_trade(self, target_grid: int, price: float):
        """
        执行网格交易。

        Args:
            target_grid: 目标网格位置
            price:       当前价格
        """
        if target_grid > self._grid_position:
            # 价格下跌，需要加仓（买入）
            diff = target_grid - self._grid_position
            for i in range(diff):
                grid_price = self._base_price * (1 + (self._grid_position + i + 1) * self.grid_size)
                volume = self.base_volume
                # 检查是否超过最大持仓
                current_pos = self.get_position(self.symbol)
                if current_pos + volume > self.max_position:
                    volume = self.max_position - current_pos
                if volume > 0:
                    self.buy(self.symbol, volume=volume, price=grid_price, order_type="LIMIT")
                    logger.info(
                        "[%s] 网格买入: %.4f @ %.4f (+%d)", self.name, volume, grid_price, self._grid_position + i + 1
                    )
                    self._trade_count += 1

            self._grid_position = target_grid

        elif target_grid < self._grid_position:
            # 价格上涨，需要减仓（卖出）
            diff = self._grid_position - target_grid
            current_pos = self.get_position(self.symbol)
            sell_volume = min(diff * self.base_volume, current_pos)

            if sell_volume > 0:
                # 优先卖出利润最大的部分
                profit_ratio = self.get_profit_ratio(self.symbol, price)
                if profit_ratio > 0 or sell_volume >= self.base_volume:
                    self.sell(self.symbol, volume=sell_volume, price=price, order_type="LIMIT")
                    logger.info(
                        "[%s] 网格卖出: %d @ %.4f (-%d, 盈利%.2f%%)",
                        self.name,
                        sell_volume,
                        price,
                        self._grid_position,
                        profit_ratio * 100,
                    )
                    self._trade_count += 1
                    # 更新利润统计
                    entry = self.get_entry_price(self.symbol)
                    self._total_profit += (price - entry) * sell_volume

            self._grid_position = target_grid

    def on_stop(self):
        """策略停止时，平掉所有持仓"""
        current_pos = self.get_position(self.symbol)
        if current_pos > 0 and self._last_price:
            logger.info("[%s] 策略停止，平仓: %d @ %.4f", self.name, current_pos, self._last_price)
            self.sell_all(self.symbol)

    def get_info(self) -> dict[str, Any]:
        """获取策略详细信息"""
        info = super().get_info()
        info.update(
            {
                "symbol": self.symbol,
                "base_price": self._base_price,
                "grid_position": self._grid_position,
                "last_price": self._last_price,
                "total_profit": self._total_profit,
                "trade_count": self._trade_count,
                "upper_price": self.upper_price,
                "lower_price": self.lower_price,
            }
        )
        return info

    def get_performance(self) -> dict[str, Any]:
        """获取策略绩效"""
        return {
            "total_profit": self._total_profit,
            "trade_count": self._trade_count,
            "current_position": self.get_position(self.symbol),
            "last_price": self._last_price,
            "grid_position": self._grid_position,
        }
