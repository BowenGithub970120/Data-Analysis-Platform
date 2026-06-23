"""测试回测领域服务 - BacktestService

覆盖 src/apps/backtest/domain/services.py。
"""

import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from backend.src.apps.backtest.domain.entities import (
    Backtest,
    BacktestStatus,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
)
from backend.src.apps.backtest.domain.services import BacktestService


class TestBacktestService:
    """测试 BacktestService"""

    @pytest.fixture
    def service(self):
        return BacktestService()

    @pytest.fixture
    def sample_backtest(self):
        backtest = Backtest(
            id=1,
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            initial_capital=1000000.0,
            commission=0.0003,
            status=BacktestStatus.PENDING,
        )
        return backtest

    # ── create_backtest ────────────────────────────────────────────

    def test_create_backtest_basic(self, service):
        """测试创建回测（基本）"""
        result = service.create_backtest(
            strategy_id=1,
            name="新回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
        )
        assert result.strategy_id == 1
        assert result.name == "新回测"
        assert result.status == BacktestStatus.PENDING
        assert result.initial_capital == 1000000.0
        assert result.commission == 0.0003

    def test_create_backtest_with_custom_capital(self, service):
        """测试创建回测（自定义资金）"""
        result = service.create_backtest(
            strategy_id=2,
            name="自定义资金",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            initial_capital=500000.0,
            commission=0.0005,
        )
        assert result.initial_capital == 500000.0
        assert result.commission == 0.0005

    # ── start_backtest ─────────────────────────────────────────────

    def test_start_backtest(self, service, sample_backtest):
        """测试开始回测"""
        service.start_backtest(sample_backtest)
        assert sample_backtest.status == BacktestStatus.RUNNING

    def test_start_backtest_emits_event(self, service, sample_backtest):
        """测试开始回测触发事件"""
        service.start_backtest(sample_backtest)
        events = service.get_and_clear_events()
        assert len(events) == 1
        assert events[0].event_type == "BacktestStarted"

    def test_start_backtest_event_contains_data(self, service, sample_backtest):
        """测试开始事件包含正确数据"""
        service.start_backtest(sample_backtest)
        events = service.get_and_clear_events()
        evt = events[0]
        assert evt.backtest_id == 1
        assert evt.strategy_id == 1
        assert evt.start_date == "2024-01-01"
        assert evt.end_date == "2024-12-31"

    # ── complete_backtest ──────────────────────────────────────────

    def test_complete_backtest(self, service, sample_backtest):
        """测试完成回测"""
        result_data = {"total_return": 0.15, "sharpe_ratio": 1.5}
        service.complete_backtest(sample_backtest, result_data)
        assert sample_backtest.status == BacktestStatus.COMPLETED

    def test_complete_backtest_emits_event(self, service, sample_backtest):
        """测试完成回测触发事件"""
        service.complete_backtest(sample_backtest, {"total_return": 0.1})
        events = service.get_and_clear_events()
        assert len(events) == 1
        assert events[0].event_type == "BacktestCompleted"

    def test_complete_backtest_event_data(self, service, sample_backtest):
        """测试完成事件数据"""
        sample_backtest.total_return = 0.15
        sample_backtest.sharpe_ratio = 1.5
        sample_backtest.max_drawdown = 0.05
        service.complete_backtest(sample_backtest, {"total_return": 0.15})
        events = service.get_and_clear_events()
        evt = events[0]
        assert evt.total_return == 0.15
        assert evt.sharpe_ratio == 1.5
        assert evt.max_drawdown == 0.05

    # ── fail_backtest ──────────────────────────────────────────────

    def test_fail_backtest(self, service, sample_backtest):
        """测试回测失败"""
        service.fail_backtest(sample_backtest, "数据加载失败")
        assert sample_backtest.status == BacktestStatus.FAILED
        # 错误信息存储在 result 中
        assert sample_backtest.result == {"error": "数据加载失败"}

    def test_fail_backtest_emits_event(self, service, sample_backtest):
        """测试回测失败触发事件"""
        service.fail_backtest(sample_backtest, "测试错误")
        events = service.get_and_clear_events()
        assert len(events) == 1
        assert events[0].event_type == "BacktestFailed"
        assert events[0].error_message == "测试错误"

    # ── report_progress ────────────────────────────────────────────

    def test_report_progress(self, service, sample_backtest):
        """测试报告进度"""
        service.report_progress(sample_backtest, 50.0, "2024-06-15")
        events = service.get_and_clear_events()
        assert len(events) == 1
        assert events[0].event_type == "BacktestProgress"
        assert events[0].progress == 50.0
        assert events[0].current_date == "2024-06-15"

    def test_report_progress_multiple(self, service, sample_backtest):
        """测试多次报告进度"""
        service.report_progress(sample_backtest, 25.0, "2024-03-15")
        service.report_progress(sample_backtest, 50.0, "2024-06-15")
        service.report_progress(sample_backtest, 75.0, "2024-09-15")
        events = service.get_and_clear_events()
        assert len(events) == 3
        assert [e.progress for e in events] == [25.0, 50.0, 75.0]

    # ── create_order ──────────────────────────────────────────────

    def test_create_order_buy(self, service, sample_backtest):
        """测试创建买入订单"""
        order = service.create_order(
            backtest=sample_backtest,
            stock_code="000001",
            side="buy",
            quantity=100,
            price=10.0,
        )
        assert order.backtest_id == 1
        assert order.stock_code == "000001"
        assert order.side == OrderSide.BUY
        assert order.quantity == 100
        assert order.status == OrderStatus.PENDING

    def test_create_order_sell(self, service, sample_backtest):
        """测试创建卖出订单"""
        order = service.create_order(
            backtest=sample_backtest,
            stock_code="000001",
            side="sell",
            quantity=100,
            price=10.5,
        )
        assert order.side == OrderSide.SELL

    def test_create_order_limit(self, service, sample_backtest):
        """测试创建限价订单"""
        order = service.create_order(
            backtest=sample_backtest,
            stock_code="000001",
            side="buy",
            quantity=100,
            price=9.5,
            order_type="limit",
        )
        assert order.order_type == OrderType.LIMIT

    def test_create_order_default_values(self, service, sample_backtest):
        """测试创建订单默认值"""
        order = service.create_order(
            backtest=sample_backtest,
            stock_code="000001",
            side="buy",
            quantity=100,
        )
        assert order.price == 0.0
        assert order.order_type == OrderType.MARKET

    # ── fill_order ─────────────────────────────────────────────────

    def test_fill_order(self, service, sample_backtest):
        """测试订单成交"""
        order = service.create_order(
            backtest=sample_backtest,
            stock_code="000001",
            side="buy",
            quantity=100,
            price=10.0,
        )
        service.fill_order(order, 10.5)
        assert order.status == OrderStatus.FILLED
        # fill() 方法会覆盖 price 为成交价格
        assert order.price == 10.5
        assert order.filled_quantity == 100

    def test_fill_order_emits_event(self, service, sample_backtest):
        """测试订单成交触发事件"""
        order = service.create_order(
            backtest=sample_backtest,
            stock_code="000001",
            side="buy",
            quantity=100,
            price=10.0,
        )
        service.fill_order(order, 10.5)
        events = service.get_and_clear_events()
        assert len(events) == 1
        assert events[0].event_type == "OrderFilled"
        assert events[0].stock_code == "000001"
        assert events[0].price == 10.5

    # ── calculate_position ─────────────────────────────────────────

    def test_calculate_position(self, service):
        """测试计算持仓"""
        position = service.calculate_position(
            backtest_id=1,
            stock_code="000001",
            quantity=1000,
            avg_cost=10.0,
            current_price=12.0,
            realized_pnl=500.0,
        )
        assert isinstance(position, Position)
        assert position.backtest_id == 1
        assert position.stock_code == "000001"
        assert position.quantity == 1000
        assert position.avg_cost == 10.0
        assert position.current_price == 12.0
        assert position.realized_pnl == 500.0

    # ── get_and_clear_events ────────────────────────────────────────

    def test_get_and_clear_events(self, service, sample_backtest):
        """测试获取并清除事件"""
        service.start_backtest(sample_backtest)
        service.report_progress(sample_backtest, 50.0, "2024-06-15")
        events1 = service.get_and_clear_events()
        assert len(events1) == 2
        events2 = service.get_and_clear_events()
        assert len(events2) == 0

    # ── 事件顺序测试 ──────────────────────────────────────────────

    def test_full_backtest_lifecycle_events(self, service, sample_backtest):
        """测试完整回测生命周期的事件顺序"""
        # 开始
        service.start_backtest(sample_backtest)
        # 进度
        service.report_progress(sample_backtest, 33.0, "2024-04-01")
        service.report_progress(sample_backtest, 66.0, "2024-08-01")
        # 完成
        sample_backtest.total_return = 0.20
        sample_backtest.sharpe_ratio = 1.8
        sample_backtest.max_drawdown = 0.03
        service.complete_backtest(sample_backtest, {"total_return": 0.20})

        events = service.get_and_clear_events()
        assert len(events) == 4
        assert [e.event_type for e in events] == [
            "BacktestStarted",
            "BacktestProgress",
            "BacktestProgress",
            "BacktestCompleted",
        ]
