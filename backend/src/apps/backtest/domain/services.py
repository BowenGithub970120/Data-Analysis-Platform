"""回测交易上下文 - 领域服务"""

import logging
from datetime import date
from typing import Any

from .entities import Backtest, BacktestStatus, Order, OrderStatus, Position
from .events import BacktestCompleted, BacktestFailed, BacktestProgress, BacktestStarted, OrderFilled

logger = logging.getLogger(__name__)


class BacktestService:
    """
    回测领域服务

    封装回测相关的业务逻辑。
    """

    def __init__(self):
        self._events: list[Any] = []

    def create_backtest(
        self,
        strategy_id: int,
        name: str,
        start_date: date,
        end_date: date,
        initial_capital: float = 1000000.0,
        commission: float = 0.0003,
    ) -> Backtest:
        """
        创建回测

        Args:
            strategy_id: 策略ID
            name: 回测名称
            start_date: 开始日期
            end_date: 结束日期
            initial_capital: 初始资金
            commission: 佣金费率

        Returns:
            Backtest: 创建的回测实体
        """
        backtest = Backtest(
            strategy_id=strategy_id,
            name=name,
            start_date=start_date,
            end_date=end_date,
            initial_capital=initial_capital,
            commission=commission,
            status=BacktestStatus.PENDING,
        )
        return backtest

    def start_backtest(self, backtest: Backtest) -> Backtest:
        """
        开始回测

        Args:
            backtest: 回测实体

        Returns:
            Backtest: 更新后的回测
        """
        backtest.start()
        self._events.append(
            BacktestStarted(
                backtest_id=backtest.id or 0,
                strategy_id=backtest.strategy_id,
                start_date=backtest.start_date.isoformat(),
                end_date=backtest.end_date.isoformat(),
            )
        )
        return backtest

    def complete_backtest(self, backtest: Backtest, result: dict[str, Any]) -> Backtest:
        """
        完成回测

        Args:
            backtest: 回测实体
            result: 回测结果

        Returns:
            Backtest: 更新后的回测
        """
        backtest.complete(result)
        self._events.append(
            BacktestCompleted(
                backtest_id=backtest.id or 0,
                strategy_id=backtest.strategy_id,
                total_return=backtest.total_return,
                sharpe_ratio=backtest.sharpe_ratio,
                max_drawdown=backtest.max_drawdown,
            )
        )
        return backtest

    def fail_backtest(self, backtest: Backtest, error: str) -> Backtest:
        """
        回测失败

        Args:
            backtest: 回测实体
            error: 错误信息

        Returns:
            Backtest: 更新后的回测
        """
        backtest.fail(error)
        self._events.append(
            BacktestFailed(
                backtest_id=backtest.id or 0,
                error_message=error,
            )
        )
        return backtest

    def report_progress(self, backtest: Backtest, progress: float, current_date: str) -> None:
        """
        报告回测进度

        Args:
            backtest: 回测实体
            progress: 进度百分比 (0-100)
            current_date: 当前处理日期
        """
        self._events.append(
            BacktestProgress(
                backtest_id=backtest.id or 0,
                progress=progress,
                current_date=current_date,
            )
        )

    def create_order(
        self,
        backtest: Backtest,
        stock_code: str,
        side: str,
        quantity: int,
        price: float = 0.0,
        order_type: str = "market",
    ) -> Order:
        """
        创建订单

        Args:
            backtest: 回测实体
            stock_code: 股票代码
            side: 买卖方向
            quantity: 数量
            price: 价格
            order_type: 订单类型

        Returns:
            Order: 创建的订单
        """
        from .entities import OrderSide, OrderType

        order = Order(
            backtest_id=backtest.id or 0,
            stock_code=stock_code,
            side=OrderSide.BUY if side == "buy" else OrderSide.SELL,
            order_type=OrderType.MARKET if order_type == "market" else OrderType.LIMIT,
            price=price,
            quantity=quantity,
            status=OrderStatus.PENDING,
        )
        return order

    def fill_order(self, order: Order, fill_price: float) -> Order:
        """
        订单成交

        Args:
            order: 订单实体
            fill_price: 成交价格

        Returns:
            Order: 更新后的订单
        """
        order.fill(order.quantity, fill_price)
        self._events.append(
            OrderFilled(
                backtest_id=order.backtest_id,
                order_id=order.id or 0,
                stock_code=order.stock_code,
                side=order.side.value,
                price=fill_price,
                quantity=order.filled_quantity,
            )
        )
        return order

    def calculate_position(
        self,
        backtest_id: int,
        stock_code: str,
        quantity: int,
        avg_cost: float,
        current_price: float,
        realized_pnl: float = 0.0,
    ) -> Position:
        """
        计算持仓

        Args:
            backtest_id: 回测ID
            stock_code: 股票代码
            quantity: 持仓数量
            avg_cost: 平均成本
            current_price: 当前价格
            realized_pnl: 已实现盈亏

        Returns:
            Position: 持仓实体
        """
        return Position(
            backtest_id=backtest_id,
            stock_code=stock_code,
            quantity=quantity,
            avg_cost=avg_cost,
            current_price=current_price,
            realized_pnl=realized_pnl,
        )

    def get_and_clear_events(self) -> list[Any]:
        """获取并清除所有待发布的事件"""
        events = self._events.copy()
        self._events.clear()
        return events
