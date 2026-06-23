"""测试回测领域实体 - Backtest, Order, Position

覆盖 src/apps/backtest/domain/entities.py 的所有方法。
"""

import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from backend.src.apps.backtest.domain.entities import (
    Backtest,
    BacktestStatus,
    Order,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
)


class TestBacktestEntity:
    """测试 Backtest 实体"""

    @pytest.fixture
    def backtest(self):
        return Backtest(
            id=1,
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            initial_capital=1000000.0,
            commission=0.0003,
            status=BacktestStatus.PENDING,
        )

    # ── 生命周期方法 ──────────────────────────────────────────────

    def test_start(self, backtest):
        """测试开始回测"""
        backtest.start()
        assert backtest.status == BacktestStatus.RUNNING

    def test_complete_with_summary(self, backtest):
        """测试完成回测（含完整摘要）"""
        result = {
            "summary": {
                "final_value": "¥1,200,000",
                "total_return": "15.5%",
                "annual_return": "12.3%",
                "sharpe_ratio": "1.8",
                "max_drawdown": "8.2%",
                "max_drawdown_duration": 45,
                "win_rate": "55.5%",
                "profit_loss_ratio": "1.5",
                "total_trades": 120,
            }
        }
        backtest.complete(result)
        assert backtest.status == BacktestStatus.COMPLETED
        assert backtest.completed_at is not None
        assert backtest.result == result
        # 验证指标提取
        assert backtest.final_value == 1200000.0
        assert backtest.total_return == 0.155
        assert abs(backtest.annual_return - 0.123) < 0.0001  # 浮点精度
        assert backtest.sharpe_ratio == 1.8
        assert abs(backtest.max_drawdown - 0.082) < 0.0001  # 浮点精度
        assert backtest.max_drawdown_duration == 45
        assert backtest.win_rate == 0.555
        assert backtest.profit_loss_ratio == 1.5
        assert backtest.total_trades == 120

    def test_complete_without_summary(self, backtest):
        """测试完成回测（无摘要）"""
        result = {"data": []}
        backtest.complete(result)
        assert backtest.status == BacktestStatus.COMPLETED
        assert backtest.completed_at is not None

    def test_fail(self, backtest):
        """测试回测失败"""
        backtest.fail("数据加载失败")
        assert backtest.status == BacktestStatus.FAILED
        assert backtest.completed_at is not None
        assert backtest.result == {"error": "数据加载失败"}

    def test_cancel_pending(self, backtest):
        """测试取消待执行的回测"""
        backtest.cancel()
        assert backtest.status == BacktestStatus.CANCELLED

    def test_cancel_running(self, backtest):
        """测试取消执行中的回测"""
        backtest.start()
        backtest.cancel()
        assert backtest.status == BacktestStatus.CANCELLED

    def test_cancel_completed_fails(self, backtest):
        """测试取消已完成的回测无效"""
        backtest.complete({})
        original_status = backtest.status
        backtest.cancel()
        assert backtest.status == original_status  # 状态不变

    def test_cancel_failed_fails(self, backtest):
        """测试取消已失败的回测无效"""
        backtest.fail("错误")
        original_status = backtest.status
        backtest.cancel()
        assert backtest.status == original_status

    # ── _extract_metrics ─────────────────────────────────────────

    def test_extract_metrics_with_yuan_symbol(self, backtest):
        """测试提取含人民币符号的指标"""
        result = {
            "summary": {
                "final_value": "¥1,234,567.89",
                "total_return": "20%",
                "annual_return": "15%",
                "sharpe_ratio": "2.0",
                "max_drawdown": "10%",
                "max_drawdown_duration": 30,
                "win_rate": "60%",
                "profit_loss_ratio": "1.2",
                "total_trades": 50,
            }
        }
        backtest.complete(result)
        assert backtest.final_value == 1234567.89

    def test_extract_metrics_with_commas(self, backtest):
        """测试提取含逗号的数字"""
        result = {
            "summary": {
                "final_value": "1,500,000",
                "total_return": "50%",
                "annual_return": "25%",
                "sharpe_ratio": "3.0",
                "max_drawdown": "5%",
                "max_drawdown_duration": 10,
                "win_rate": "70%",
                "profit_loss_ratio": "2.0",
                "total_trades": 200,
            }
        }
        backtest.complete(result)
        assert backtest.final_value == 1500000.0

    def test_extract_metrics_missing_fields(self, backtest):
        """测试提取缺失字段时的默认值"""
        result = {"summary": {}}
        backtest.complete(result)
        assert backtest.final_value == 0.0
        assert backtest.total_return == 0.0
        assert backtest.sharpe_ratio == 0.0
        assert backtest.total_trades == 0

    # ── to_dict ─────────────────────────────────────────────────

    def test_to_dict(self, backtest):
        """测试转换为字典"""
        data = backtest.to_dict()
        assert data["id"] == 1
        assert data["strategy_id"] == 1
        assert data["name"] == "测试回测"
        assert data["start_date"] == "2024-01-01"
        assert data["end_date"] == "2024-12-31"
        assert data["initial_capital"] == 1000000.0
        assert data["status"] == "pending"

    def test_to_dict_with_completed_at(self, backtest):
        """测试转换已完成的回测"""
        backtest.complete({})
        data = backtest.to_dict()
        assert data["completed_at"] is not None


class TestOrderEntity:
    """测试 Order 实体"""

    @pytest.fixture
    def order(self):
        return Order(
            id=1,
            backtest_id=1,
            stock_code="000001",
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            price=10.0,
            quantity=100,
            status=OrderStatus.PENDING,
        )

    # ── 属性 ───────────────────────────────────────────────────

    def test_is_buy(self, order):
        """测试 is_buy 属性"""
        assert order.is_buy is True
        order.side = OrderSide.SELL
        assert order.is_buy is False

    def test_is_sell(self, order):
        """测试 is_sell 属性"""
        assert order.is_sell is False
        order.side = OrderSide.SELL
        assert order.is_sell is True

    def test_remaining_quantity(self, order):
        """测试 remaining_quantity 属性"""
        assert order.remaining_quantity == 100
        order.filled_quantity = 30
        assert order.remaining_quantity == 70

    def test_remaining_quantity_fully_filled(self, order):
        """测试完全成交后的剩余数量"""
        order.filled_quantity = 100
        assert order.remaining_quantity == 0

    # ── 生命周期方法 ────────────────────────────────────────────

    def test_fill(self, order):
        """测试订单成交"""
        order.fill(50, 10.5)
        assert order.filled_quantity == 50
        assert order.price == 10.5
        assert order.status == OrderStatus.FILLED
        assert order.filled_at is not None

    def test_fill_full_quantity(self, order):
        """测试全额成交"""
        order.fill(100, 10.0)
        assert order.filled_quantity == 100
        assert order.remaining_quantity == 0

    def test_cancel_pending_order(self, order):
        """测试取消待成交订单"""
        order.cancel()
        assert order.status == OrderStatus.CANCELLED

    def test_cancel_filled_order_fails(self, order):
        """测试取消已成交订单无效"""
        order.fill(100, 10.0)
        original_status = order.status
        order.cancel()
        assert order.status == original_status

    # ── to_dict ─────────────────────────────────────────────────

    def test_to_dict(self, order):
        """测试转换为字典"""
        data = order.to_dict()
        assert data["id"] == 1
        assert data["backtest_id"] == 1
        assert data["stock_code"] == "000001"
        assert data["side"] == "buy"
        assert data["order_type"] == "market"
        assert data["price"] == 10.0
        assert data["quantity"] == 100
        assert data["status"] == "pending"

    def test_to_dict_filled_order(self, order):
        """测试转换已成交订单"""
        order.fill(100, 10.5)
        data = order.to_dict()
        assert data["filled_quantity"] == 100
        assert data["price"] == 10.5
        assert data["status"] == "filled"
        assert data["filled_at"] is not None


class TestPositionEntity:
    """测试 Position 实体"""

    @pytest.fixture
    def position(self):
        return Position(
            backtest_id=1,
            stock_code="000001",
            quantity=1000,
            avg_cost=10.0,
            current_price=12.0,
            realized_pnl=500.0,
        )

    # ── 属性 ───────────────────────────────────────────────────

    def test_market_value(self, position):
        """测试市值计算"""
        assert position.market_value == 12000.0  # 1000 * 12.0

    def test_cost(self, position):
        """测试持仓成本"""
        assert position.cost == 10000.0  # 1000 * 10.0

    def test_unrealized_pnl(self, position):
        """测试浮动盈亏"""
        # 12000 - 10000 = 2000
        assert position.unrealized_pnl == 2000.0

    def test_unrealized_pnl_rate(self, position):
        """测试浮动盈亏率"""
        # 2000 / 10000 = 0.2
        assert position.unrealized_pnl_rate == 0.2

    def test_unrealized_pnl_rate_zero_cost(self):
        """测试零成本时的盈亏率"""
        pos = Position(
            backtest_id=1,
            stock_code="000001",
            quantity=0,
            avg_cost=0.0,
            current_price=12.0,
        )
        assert pos.unrealized_pnl_rate == 0.0

    def test_zero_position(self):
        """测试零持仓"""
        pos = Position(
            backtest_id=1,
            stock_code="000001",
            quantity=0,
            avg_cost=0.0,
            current_price=12.0,
        )
        assert pos.market_value == 0.0
        assert pos.cost == 0.0
        assert pos.unrealized_pnl == 0.0

    def test_profitable_position(self):
        """测试盈利持仓"""
        pos = Position(
            backtest_id=1,
            stock_code="000001",
            quantity=500,
            avg_cost=20.0,
            current_price=25.0,
        )
        assert pos.market_value == 12500.0  # 500 * 25
        assert pos.cost == 10000.0  # 500 * 20
        assert pos.unrealized_pnl == 2500.0
        assert pos.unrealized_pnl_rate == 0.25

    def test_loss_position(self):
        """测试亏损持仓"""
        pos = Position(
            backtest_id=1,
            stock_code="000001",
            quantity=1000,
            avg_cost=15.0,
            current_price=10.0,
        )
        assert pos.unrealized_pnl == -5000.0  # 亏损
        assert abs(pos.unrealized_pnl_rate - (-1 / 3)) < 0.0001  # 浮点精度

    # ── to_dict ─────────────────────────────────────────────────

    def test_to_dict(self, position):
        """测试转换为字典"""
        data = position.to_dict()
        assert data["backtest_id"] == 1
        assert data["stock_code"] == "000001"
        assert data["quantity"] == 1000
        assert data["avg_cost"] == 10.0
        assert data["current_price"] == 12.0
        assert data["market_value"] == 12000.0
        assert data["cost"] == 10000.0
        assert data["unrealized_pnl"] == 2000.0
        assert data["unrealized_pnl_rate"] == 0.2
        assert data["realized_pnl"] == 500.0


class TestEntityEdgeCases:
    """测试实体边界情况"""

    def test_backtest_without_id(self):
        """测试无 ID 的回测"""
        b = Backtest(strategy_id=1, name="测试")
        assert b.id is None
        b.start()
        assert b.status == BacktestStatus.RUNNING

    def test_order_without_id(self):
        """测试无 ID 的订单"""
        o = Order(backtest_id=1, stock_code="000001", side=OrderSide.BUY, quantity=100)
        assert o.id is None
        o.fill(100, 10.0)
        assert o.status == OrderStatus.FILLED

    def test_backtest_with_none_completed_at(self):
        """测试未完成回测的 completed_at"""
        b = Backtest(strategy_id=1, name="测试")
        assert b.completed_at is None
        data = b.to_dict()
        assert data["completed_at"] is None

    def test_order_with_none_filled_at(self):
        """测试未成交订单的 filled_at"""
        o = Order(backtest_id=1, stock_code="000001", side=OrderSide.BUY, quantity=100)
        assert o.filled_at is None
        data = o.to_dict()
        assert data["filled_at"] is None

    def test_order_limit_type(self):
        """测试限价单"""
        o = Order(
            backtest_id=1,
            stock_code="000001",
            side=OrderSide.SELL,
            order_type=OrderType.LIMIT,
            price=15.0,
            quantity=200,
        )
        assert o.order_type == OrderType.LIMIT
        assert o.is_sell is True

    def test_order_stop_type(self):
        """测试止损单"""
        o = Order(
            backtest_id=1,
            stock_code="000001",
            side=OrderSide.SELL,
            order_type=OrderType.STOP,
            price=8.0,
            quantity=100,
        )
        assert o.order_type == OrderType.STOP
