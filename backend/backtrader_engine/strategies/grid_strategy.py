import logging

logger = logging.getLogger(__name__)

"""
Backtrader 网格交易策略
=======================
从 EasyXT GridStrategy 1:1 移植到 Backtrader。

【回测引擎切换说明】
- 本策略为回测专用，替代原有的 EasyXT GridStrategy
- 实盘交易相关代码（backend/easyxt_core/）完全保留，零改动

策略原理：
- 将价格区间划分为 N 个网格
- 价格下跌时买入网格数量，上涨时卖出
- 自动低买高卖，赚取波动收益

参数（与原 EasyXT GridStrategy 完全对齐）：
    grid_size:       网格间距比例（默认 0.02 即 2%）
    grid_count:      最大网格层数（默认 10）
    upper_price:    网格价格上限（默认 0.0，自动计算）
    lower_price:    网格价格下限（默认 0.0，自动计算）
    base_volume:     基础下单量（默认 100）
    max_position:    最大持仓数量限制（默认 10000）
    base_price:      基准价格（默认 0.0，自动计算）

Author: AI Assistant
"""

from datetime import datetime
from typing import Any

import backtrader as bt

from .base import BaseStrategy


class GridAnalyzer(bt.Analyzer):
    """
    网格专属分析器
    继承 bt.Analyzer，计算并输出网格策略专属指标。
    """

    def __init__(self):
        self.grid_profit = 0.0  # 网格总利润
        self.completed_grids = 0  # 完成的网格层数
        self.grid_trades = 0  # 网格交易次数
        self.total_buy_volume = 0  # 累计买入量
        self.total_sell_volume = 0  # 累计卖出量
        self.max_grids_active = 0  # 最大活跃网格数
        self._current_active_grids = 0

    def notify_order(self, order):
        """订单完成时更新统计"""
        if order.status in [order.Completed]:
            if order.isbuy():
                self.total_buy_volume += abs(order.executed.size)
                self.grid_trades += 1
            elif order.issell():
                self.total_sell_volume += abs(order.executed.size)
                self.grid_trades += 1
                # 每次卖出视为完成一个网格层
                self.completed_grids += 1

    def get_analysis(self) -> dict[str, Any]:
        """返回分析结果"""
        return {
            "grid_profit": round(self.grid_profit, 2),
            "completed_grids": self.completed_grids,
            "grid_trades": self.grid_trades,
            "total_buy_volume": self.total_buy_volume,
            "total_sell_volume": self.total_sell_volume,
            "max_grids_active": self.max_grids_active,
        }


class GridStrategy(BaseStrategy):
    """
    Backtrader 网格交易策略

    1:1 复刻 EasyXT GridStrategy 逻辑：
    - 初始化基准价格和网格范围
    - 逐 Bar 计算价格变动比例，确定目标网格层
    - 价格下跌（目标层 > 当前层）→ 买入加仓
    - 价格上涨（目标层 < 当前层）→ 卖出减仓
    - 最大持仓限制校验

    继承 BaseStrategy 以复用 get_kline_data/get_equity_curve/get_drawdown_curve 等接口。
    """

    # ── 参数定义（与原 EasyXT GridStrategy params 完全对齐）────────────
    params = (
        ("grid_size", 0.02),  # 网格间距（百分比）
        ("grid_count", 10),  # 最大网格层数
        ("upper_price", 0.0),  # 价格上限（0=自动）
        ("lower_price", 0.0),  # 价格下限（0=自动）
        ("base_volume", 100),  # 基础下单量
        ("max_position", 10000),  # 最大持仓限制
        ("base_price", 0.0),  # 基准价格（0=自动）
    )

    def __init__(self):
        super().__init__()

        # ── 内部状态（与原 EasyXT GridStrategy 一致）────────────────
        self._base_price: float | None = None  # 基准价格
        self._grid_position: int = 0  # 当前网格持仓位置
        self._last_price: float | None = None  # 上一个收盘价
        self._total_profit: float = 0.0  # 累计利润
        self._trade_count: int = 0  # 累计交易次数
        self._initialized: bool = False  # 是否已完成初始化

        # ── 网格专属交易记录（区别于 BaseStrategy.trades 的通用格式）──────
        self._trade_records: list[dict] = []
        self._buy_price: float = 0.0
        self._buy_date: str | None = None
        self._buy_volume: int = 0

        # ── 分析器引用 ───────────────────────────────────────────
        self._grid_analyzer: GridAnalyzer | None = None

    def log(self, txt, dt=None):
        """日志输出"""
        dt = dt or self.datas[0].datetime.date(0)
        logger.info(f"[{dt.isoformat()}] GridStrategy: {txt}")

    # ── 生命周期 ─────────────────────────────────────────────────────────────

    def start(self):
        """策略启动——调用 BaseStrategy.start() 记录初始资金，再打印网格参数"""
        super().start()
        self._log_start()

    def next(self):
        """每根K线执行一次（核心逻辑）"""
        # ── 1. 复用 BaseStrategy 记录K线和权益 ───────────────
        super().next()

        data = self.datas[0]
        dt = data.datetime.date(0)
        price = float(data.close[0])

        if price <= 0:
            return

        # ── 3. 初始化基准价格 ────────────────────────────────
        # 1:1 复刻原 EasyXT GridStrategy 初始化逻辑
        if not self._initialized:
            if self.params.upper_price > 0 and self.params.lower_price > 0:
                self._base_price = (self.params.upper_price + self.params.lower_price) / 2
            else:
                self._base_price = price
                # 自动计算上下限
                half_range = price * self.params.grid_size * self.params.grid_count / 2
                self._upper_price_auto = price + half_range
                self._lower_price_auto = price - half_range
            self._initialized = True
            self.log(
                f"初始化完成: 基准价格={self._base_price:.4f}, "
                f"网格间距={self.params.grid_size * 100:.2f}%, "
                f"层数={self.params.grid_count}"
            )

        # 实际使用的上下限（优先用用户指定值，否则用自动计算值）
        upper_price = self.params.upper_price if self.params.upper_price > 0 else self._upper_price_auto
        lower_price = self.params.lower_price if self.params.lower_price > 0 else self._lower_price_auto

        # ── 4. 边界检查 ───────────────────────────────────────
        if price < lower_price or price > upper_price:
            # 价格超出网格范围，仅记录
            return

        # ── 5. 计算目标网格位置 ──────────────────────────────
        # 1:1 复刻原逻辑: price_ratio = (price - base_price) / base_price
        price_ratio = (price - self._base_price) / self._base_price
        target_grid = int(price_ratio / self.params.grid_size)
        # 限制在 [-grid_count, grid_count] 范围内
        target_grid = max(-self.params.grid_count, min(self.params.grid_count, target_grid))

        # ── 6. 执行网格交易 ───────────────────────────────────
        self._execute_grid_trade(target_grid, price, dt)

    def notify_order(self, order):
        """订单通知"""
        if order.status in [order.Submitted, order.Accepted]:
            return

        dt = self.datas[0].datetime.date(0)
        self.datas[0]

        if order.status in [order.Completed]:
            if order.isbuy():
                self._buy_price = order.executed.price
                self._buy_date = dt.strftime("%Y-%m-%d")
                self._buy_volume = order.executed.size

                self._trade_records.append(
                    {
                        "date": dt.strftime("%Y-%m-%d"),
                        "side": "buy",
                        "price": round(float(order.executed.price), 2),
                        "volume": int(order.executed.size),
                        "amount": round(float(order.executed.price * order.executed.size), 2),
                        "commission": round(float(order.executed.comm), 2),
                        "pnl": 0,
                        "pnl_rate": 0,
                    }
                )

            elif order.issell():
                pnl = (order.executed.price - self._buy_price) * order.executed.size
                pnl_rate = pnl / (self._buy_price * self._buy_volume) if self._buy_price > 0 else 0
                self._total_profit += pnl

                # 更新对应买入记录
                for trade in reversed(self._trade_records):
                    if trade["side"] == "buy" and "pnl" in trade and trade["pnl"] == 0:
                        trade["pnl"] = round(float(pnl), 2)
                        trade["pnl_rate"] = round(float(pnl_rate * 100), 2)
                        if self._buy_date:
                            holding_days = (dt - datetime.strptime(self._buy_date, "%Y-%m-%d").date()).days
                            trade["holding_days"] = holding_days
                        break

                self._trade_records.append(
                    {
                        "date": dt.strftime("%Y-%m-%d"),
                        "side": "sell",
                        "price": round(float(order.executed.price), 2),
                        "volume": int(order.executed.size),
                        "amount": round(float(order.executed.price * order.executed.size), 2),
                        "commission": round(float(order.executed.comm), 2),
                        "pnl": round(float(pnl), 2),
                        "pnl_rate": round(float(pnl_rate * 100), 2),
                        "holding_days": (dt - datetime.strptime(self._buy_date, "%Y-%m-%d").date()).days
                        if self._buy_date
                        else 0,
                    }
                )

                self._buy_price = 0
                self._buy_date = None
                self._buy_volume = 0

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log(f"订单失败: {order.status}")

    def stop(self):
        """策略停止时，平掉所有持仓"""
        current_pos = self.getposition().size
        if current_pos > 0:
            price = self.datas[0].close[0]
            self.log(f"策略停止，平仓: {current_pos} @ {price:.4f}")
            self.close()

    # ── 核心交易逻辑（1:1 复刻原 EasyXT GridStrategy）────────────────────

    def _execute_grid_trade(self, target_grid: int, price: float, dt):
        """
        执行网格交易

        Args:
            target_grid:  目标网格位置（与基准价格的偏差层数）
            price:        当前价格
            dt:           当前日期
        """
        self.datas[0]

        # ── 价格下跌 → 加仓（买入）────────────────────────────
        if target_grid > self._grid_position:
            diff = target_grid - self._grid_position
            for i in range(diff):
                # 计算该网格的理论买入价格
                grid_price = self._base_price * (1 + (self._grid_position + i + 1) * self.params.grid_size)
                volume = self.params.base_volume

                # 最大持仓限制校验（1:1 复刻原逻辑）
                current_pos = self.getposition().size
                if current_pos + volume > self.params.max_position:
                    volume = self.params.max_position - current_pos

                if volume > 0:
                    self.buy()
                    self._trade_count += 1
                    self.log(f"网格买入: {volume} 手 @ {grid_price:.4f} (+{self._grid_position + i + 1}层)")

            self._grid_position = target_grid

        # ── 价格上涨 → 减仓（卖出）────────────────────────────
        elif target_grid < self._grid_position:
            diff = self._grid_position - target_grid
            current_pos = self.getposition().size
            sell_volume = min(diff * self.params.base_volume, current_pos)

            if sell_volume > 0:
                self.sell()
                self._trade_count += 1
                self.log(f"网格卖出: {sell_volume} 手 @ {price:.4f} (-{self._grid_position}层)")

            self._grid_position = target_grid

    # ── 数据记录 ─────────────────────────────────────────────────────────────

    def _log_start(self):
        """启动日志"""
        self.log(
            f"网格策略参数: grid_size={self.params.grid_size}, "
            f"grid_count={self.params.grid_count}, "
            f"base_volume={self.params.base_volume}, "
            f"max_position={self.params.max_position}"
        )

    # ── 数据获取接口（供 BacktraderEngine 提取）──────────────────────────

    def get_indicators(self) -> dict[str, list]:
        """返回网格专属指标数据"""
        return {
            "grid_position": [self._grid_position] * len(self._kline_data),
            "grid_profit": [self._total_profit],
        }

    def get_trades(self) -> list[dict]:
        """返回网格交易记录（包含完整的买卖配对及盈亏信息）"""
        return self._trade_records

    def get_grid_performance(self) -> dict[str, Any]:
        """获取网格策略专属绩效（兼容原 EasyXT 接口）"""
        return {
            "total_profit": round(self._total_profit, 2),
            "trade_count": self._trade_count,
            "current_position": self.getposition().size,
            "last_price": self._last_price,
            "grid_position": self._grid_position,
            "base_price": self._base_price,
            "upper_price": self.params.upper_price if self.params.upper_price > 0 else self._upper_price_auto,
            "lower_price": self.params.lower_price if self.params.lower_price > 0 else self._lower_price_auto,
        }
