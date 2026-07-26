"""回测模块 - 领域层测试

覆盖 backend/src/apps/backtest/domain/ 下的：
- entities.py (Backtest, Order, Position 实体 + 枚举)
- value_objects.py (Percent, Commission, BacktestConfig)
- services.py (BacktestService 领域服务)
- events.py (领域事件)
- repositories.py (InMemory 仓储实现)
"""

from datetime import date, datetime
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from backend.src.apps.backtest.domain.entities import (
    Backtest,
    BacktestStatus,
    Order,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
)
from backend.src.apps.backtest.domain.events import (
    BacktestCompleted,
    BacktestFailed,
    BacktestProgress,
    BacktestStarted,
    DomainEvent,
    OrderFilled,
)
from backend.src.apps.backtest.domain.repositories import (
    InMemoryBacktestRepository,
    InMemoryOrderRepository,
)
from backend.src.apps.backtest.domain.services import BacktestService
from backend.src.apps.backtest.domain.value_objects import (
    BacktestConfig,
    Commission,
    Percent,
)


# ══════════════════════════════════════════════════════════════════════════════
# 枚举测试
# ══════════════════════════════════════════════════════════════════════════════


class TestBacktestStatusEnum:
    """BacktestStatus 枚举测试"""

    def test_all_status_values(self):
        assert BacktestStatus.PENDING.value == "pending"
        assert BacktestStatus.RUNNING.value == "running"
        assert BacktestStatus.COMPLETED.value == "completed"
        assert BacktestStatus.FAILED.value == "failed"
        assert BacktestStatus.CANCELLED.value == "cancelled"

    def test_status_from_value(self):
        assert BacktestStatus("running") == BacktestStatus.RUNNING
        assert BacktestStatus("completed") == BacktestStatus.COMPLETED


class TestOrderEnums:
    """OrderSide / OrderStatus / OrderType 枚举测试"""

    def test_order_side_values(self):
        assert OrderSide.BUY.value == "buy"
        assert OrderSide.SELL.value == "sell"

    def test_order_status_values(self):
        assert OrderStatus.PENDING.value == "pending"
        assert OrderStatus.FILLED.value == "filled"
        assert OrderStatus.PARTIAL.value == "partial"
        assert OrderStatus.CANCELLED.value == "cancelled"
        assert OrderStatus.REJECTED.value == "rejected"

    def test_order_type_values(self):
        assert OrderType.MARKET.value == "market"
        assert OrderType.LIMIT.value == "limit"
        assert OrderType.STOP.value == "stop"


# ══════════════════════════════════════════════════════════════════════════════
# Backtest 实体测试
# ══════════════════════════════════════════════════════════════════════════════


class TestBacktestEntity:
    """Backtest 聚合根测试"""

    def test_default_construction(self):
        """默认构造：使用默认值"""
        bt = Backtest()
        assert bt.id is None
        assert bt.strategy_id == 0
        assert bt.name == ""
        assert bt.initial_capital == 1000000.0
        assert bt.commission == 0.0003
        assert bt.status == BacktestStatus.PENDING
        assert bt.completed_at is None
        assert bt.result is None

    def test_construction_with_params(self):
        bt = Backtest(
            id=10,
            strategy_id=5,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 6, 30),
            initial_capital=500000.0,
            commission=0.0005,
        )
        assert bt.id == 10
        assert bt.strategy_id == 5
        assert bt.start_date == date(2024, 1, 1)
        assert bt.end_date == date(2024, 6, 30)
        assert bt.initial_capital == 500000.0
        assert bt.commission == 0.0005

    def test_start(self):
        bt = Backtest()
        bt.start()
        assert bt.status == BacktestStatus.RUNNING

    def test_complete_extracts_metrics(self):
        """complete() 应从结果中提取关键指标"""
        bt = Backtest(name="测试")
        result = {
            "summary": {
                "final_value": "¥1,150,000",
                "total_return": "15%",
                "annual_return": "7.5%",
                "sharpe_ratio": "1.2",
                "max_drawdown": "8%",
                "max_drawdown_duration": 45,
                "win_rate": "55%",
                "profit_loss_ratio": "1.8",
                "total_trades": 120,
            }
        }
        bt.complete(result)

        assert bt.status == BacktestStatus.COMPLETED
        assert bt.completed_at is not None
        assert bt.result == result
        # 验证指标提取
        assert bt.final_value == 1150000.0
        assert bt.total_return == 0.15
        assert bt.annual_return == 0.075
        assert bt.sharpe_ratio == 1.2
        assert bt.max_drawdown == 0.08
        assert bt.max_drawdown_duration == 45
        assert bt.win_rate == 0.55
        assert bt.profit_loss_ratio == 1.8
        assert bt.total_trades == 120

    def test_complete_with_empty_summary(self):
        """complete() 容错：summary 缺失字段时使用默认值"""
        bt = Backtest(name="测试")
        bt.complete({"summary": {}})
        assert bt.status == BacktestStatus.COMPLETED
        assert bt.final_value == 0.0
        assert bt.total_return == 0.0

    def test_complete_without_summary_key(self):
        """complete() 容错：无 summary 键时不报错"""
        bt = Backtest(name="测试")
        bt.complete({"other": "data"})
        assert bt.status == BacktestStatus.COMPLETED
        assert bt.final_value == 0.0

    def test_fail(self):
        bt = Backtest(name="测试")
        bt.fail("网络错误")
        assert bt.status == BacktestStatus.FAILED
        assert bt.completed_at is not None
        assert bt.result == {"error": "网络错误"}

    def test_cancel_pending(self):
        bt = Backtest(name="测试")
        bt.cancel()
        assert bt.status == BacktestStatus.CANCELLED

    def test_cancel_running(self):
        bt = Backtest(name="测试")
        bt.start()
        bt.cancel()
        assert bt.status == BacktestStatus.CANCELLED

    def test_cancel_completed_is_noop(self):
        """已完成的回测不能被取消"""
        bt = Backtest(name="测试")
        bt.start()
        bt.complete({"summary": {}})
        bt.cancel()
        # 状态保持 COMPLETED
        assert bt.status == BacktestStatus.COMPLETED

    def test_to_dict_full(self):
        """to_dict() 输出完整字段"""
        bt = Backtest(
            id=1,
            strategy_id=2,
            name="测试",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            initial_capital=1000000.0,
            commission=0.0003,
        )
        bt.start()
        bt.complete({"summary": {"total_return": "10%"}})

        data = bt.to_dict()
        assert data["id"] == 1
        assert data["strategy_id"] == 2
        assert data["name"] == "测试"
        assert data["start_date"] == "2024-01-01"
        assert data["end_date"] == "2024-12-31"
        assert data["status"] == "completed"
        assert data["initial_capital"] == 1000000.0
        assert data["commission"] == 0.0003
        assert data["completed_at"] is not None
        assert data["total_return"] == 0.1

    def test_to_dict_with_none_completed_at(self):
        """completed_at 为 None 时 to_dict() 也不报错"""
        bt = Backtest(id=1, name="测试")
        data = bt.to_dict()
        assert data["completed_at"] is None


# ══════════════════════════════════════════════════════════════════════════════
# Order 实体测试
# ══════════════════════════════════════════════════════════════════════════════


class TestOrderEntity:
    """Order 实体测试"""

    def test_default_construction(self):
        order = Order()
        assert order.id is None
        assert order.backtest_id == 0
        assert order.side == OrderSide.BUY
        assert order.order_type == OrderType.MARKET
        assert order.status == OrderStatus.PENDING
        assert order.filled_quantity == 0

    def test_is_buy_and_is_sell(self):
        buy = Order(side=OrderSide.BUY)
        sell = Order(side=OrderSide.SELL)
        assert buy.is_buy is True
        assert buy.is_sell is False
        assert sell.is_buy is False
        assert sell.is_sell is True

    def test_remaining_quantity(self):
        order = Order(quantity=100, filled_quantity=30)
        assert order.remaining_quantity == 70

    def test_remaining_quantity_zero(self):
        order = Order(quantity=100, filled_quantity=100)
        assert order.remaining_quantity == 0

    def test_fill(self):
        order = Order(quantity=100, status=OrderStatus.PENDING)
        order.fill(100, 10.5)
        assert order.filled_quantity == 100
        assert order.price == 10.5
        assert order.status == OrderStatus.FILLED
        assert order.filled_at is not None

    def test_cancel_pending_order(self):
        order = Order(status=OrderStatus.PENDING)
        order.cancel()
        assert order.status == OrderStatus.CANCELLED

    def test_cancel_filled_order_is_noop(self):
        """已成交订单不可取消"""
        order = Order(status=OrderStatus.FILLED)
        order.cancel()
        # 取消仅作用于 PENDING 状态
        assert order.status == OrderStatus.FILLED

    def test_to_dict(self):
        order = Order(
            id=1,
            backtest_id=2,
            stock_code="000001.SZ",
            side=OrderSide.SELL,
            order_type=OrderType.LIMIT,
            price=10.5,
            quantity=100,
            filled_quantity=50,
            status=OrderStatus.PARTIAL,
        )
        data = order.to_dict()
        assert data["id"] == 1
        assert data["backtest_id"] == 2
        assert data["stock_code"] == "000001.SZ"
        assert data["side"] == "sell"
        assert data["order_type"] == "limit"
        assert data["price"] == 10.5
        assert data["quantity"] == 100
        assert data["filled_quantity"] == 50
        assert data["status"] == "partial"

    def test_to_dict_with_none_filled_at(self):
        order = Order(id=1, status=OrderStatus.PENDING)
        data = order.to_dict()
        assert data["filled_at"] is None


# ══════════════════════════════════════════════════════════════════════════════
# Position 实体测试
# ══════════════════════════════════════════════════════════════════════════════


class TestPositionEntity:
    """Position 实体测试"""

    def test_default_construction(self):
        pos = Position()
        assert pos.backtest_id == 0
        assert pos.stock_code == ""
        assert pos.quantity == 0
        assert pos.avg_cost == 0.0
        assert pos.current_price == 0.0
        assert pos.realized_pnl == 0.0

    def test_market_value(self):
        pos = Position(quantity=100, current_price=10.5)
        assert pos.market_value == 1050.0

    def test_market_value_zero_quantity(self):
        pos = Position(quantity=0, current_price=10.5)
        assert pos.market_value == 0.0

    def test_cost(self):
        pos = Position(quantity=100, avg_cost=9.5)
        assert pos.cost == 950.0

    def test_unrealized_pnl(self):
        pos = Position(quantity=100, avg_cost=10.0, current_price=10.5)
        assert pos.unrealized_pnl == 50.0

    def test_unrealized_pnl_negative(self):
        pos = Position(quantity=100, avg_cost=10.0, current_price=9.0)
        assert pos.unrealized_pnl == -100.0

    def test_unrealized_pnl_rate(self):
        pos = Position(quantity=100, avg_cost=10.0, current_price=11.0)
        assert pos.unrealized_pnl_rate == 0.1

    def test_unrealized_pnl_rate_zero_cost(self):
        """成本为 0 时盈亏率返回 0"""
        pos = Position(quantity=0, avg_cost=0.0, current_price=10.0)
        assert pos.unrealized_pnl_rate == 0.0

    def test_to_dict(self):
        pos = Position(
            backtest_id=1,
            stock_code="000001.SZ",
            quantity=100,
            avg_cost=10.0,
            current_price=10.5,
            realized_pnl=200.0,
        )
        data = pos.to_dict()
        assert data["backtest_id"] == 1
        assert data["stock_code"] == "000001.SZ"
        assert data["quantity"] == 100
        assert data["avg_cost"] == 10.0
        assert data["current_price"] == 10.5
        assert data["market_value"] == 1050.0
        assert data["cost"] == 1000.0
        assert data["unrealized_pnl"] == 50.0
        assert data["realized_pnl"] == 200.0


# ══════════════════════════════════════════════════════════════════════════════
# 值对象测试：Percent / Commission / BacktestConfig
# ══════════════════════════════════════════════════════════════════════════════


class TestPercent:
    """Percent 百分比值对象测试"""

    def test_create_from_decimal(self):
        p = Percent(Decimal("0.15"))
        assert p.value == Decimal("0.15")

    def test_create_from_float_auto_convert(self):
        p = Percent(0.15)
        assert isinstance(p.value, Decimal)
        assert p.value == Decimal("0.15")

    def test_create_from_int_auto_convert(self):
        p = Percent(1)
        assert p.value == Decimal("1")

    def test_to_percent(self):
        assert Percent(0.15).to_percent() == 15.0
        assert Percent(0).to_percent() == 0.0

    def test_to_percent_string(self):
        assert str(Percent(0.15)) == "15.00%"
        assert Percent(0.075).to_percent_string() == "7.50%"

    def test_to_bps(self):
        assert Percent(0.15).to_bps() == 1500
        assert Percent(0.0001).to_bps() == 1

    def test_to_bps_string(self):
        assert Percent(0.15).to_bps_string() == "1500 bps"

    def test_to_decimal(self):
        p = Percent(0.15)
        assert p.to_decimal() == Decimal("0.15")

    def test_from_percent(self):
        p = Percent.from_percent(15)
        assert p.value == Decimal("0.15")
        assert p.to_percent() == 15.0

    def test_from_bps(self):
        p = Percent.from_bps(1500)
        assert p.value == Decimal("0.15")

    def test_equality(self):
        assert Percent(0.15) == Percent(0.15)
        assert Percent(0.15) != Percent(0.20)
        # 非 Percent 类型不相等
        assert Percent(0.15) != 0.15

    def test_comparison(self):
        assert Percent(0.1) < Percent(0.2)
        assert Percent(0.2) > Percent(0.1)
        assert Percent(0.1) <= Percent(0.1)
        assert Percent(0.1) >= Percent(0.1)
        assert Percent(0.1) <= Percent(0.2)
        assert Percent(0.2) >= Percent(0.1)

    def test_addition(self):
        result = Percent(0.1) + Percent(0.05)
        assert result.value == Decimal("0.15")
        # 与数字相加
        result2 = Percent(0.1) + 0.05
        assert result2.value == Decimal("0.15")

    def test_subtraction(self):
        result = Percent(0.2) - Percent(0.05)
        assert result.value == Decimal("0.15")

    def test_multiplication(self):
        result = Percent(0.15) * 2
        assert result.value == Decimal("0.30")

    def test_hash(self):
        """Percent 可哈希（frozen dataclass）"""
        s = {Percent(0.15), Percent(0.15), Percent(0.20)}
        assert len(s) == 2

    def test_repr(self):
        assert "Percent" in repr(Percent(0.15))


class TestCommission:
    """Commission 佣金值对象测试"""

    def test_default_values(self):
        c = Commission()
        assert c.rate == Decimal("0.0003")
        assert c.min_commission == Decimal("5.0")
        assert c.stamp_duty == Decimal("0.001")

    def test_create_from_float(self):
        c = Commission(rate=0.0005, min_commission=10.0, stamp_duty=0.002)
        assert c.rate == Decimal("0.0005")
        assert c.min_commission == Decimal("10.0")
        assert c.stamp_duty == Decimal("0.002")

    def test_calculate_below_min(self):
        """金额较低时取最低佣金"""
        c = Commission(rate=0.0003, min_commission=5.0)
        # 10000 * 0.0003 = 3.0 < 5.0
        assert c.calculate(10000) == 5.0

    def test_calculate_above_min(self):
        """金额较高时按费率计算"""
        c = Commission(rate=0.0003, min_commission=5.0)
        # 100000 * 0.0003 = 30.0 > 5.0
        assert c.calculate(100000) == pytest.approx(30.0)

    def test_calculate_with_sell_stamp_duty(self):
        """卖出时附加印花税"""
        c = Commission(rate=0.0003, min_commission=5.0, stamp_duty=0.001)
        # 买入：max(100000*0.0003, 5.0) = 30.0
        assert c.calculate(100000, is_sell=False) == pytest.approx(30.0)
        # 卖出：30.0 + 100000 * 0.001 = 130.0
        assert c.calculate(100000, is_sell=True) == pytest.approx(130.0)

    def test_negative_rate_raises(self):
        with pytest.raises(ValueError, match="不能为负数"):
            Commission(rate=-0.001)

    def test_negative_min_commission_raises(self):
        with pytest.raises(ValueError, match="不能为负数"):
            Commission(min_commission=-5.0)

    def test_negative_stamp_duty_raises(self):
        with pytest.raises(ValueError, match="不能为负数"):
            Commission(stamp_duty=-0.001)


class TestBacktestConfig:
    """BacktestConfig 回测配置值对象测试"""

    def test_default_values(self):
        cfg = BacktestConfig()
        assert cfg.initial_capital == 1000000.0
        assert cfg.slippage == 0.0
        assert cfg.execution_mode == "default"
        assert cfg.position_size == 100
        assert isinstance(cfg.commission, Commission)

    def test_custom_values(self):
        cfg = BacktestConfig(
            initial_capital=500000.0,
            slippage=0.001,
            execution_mode="strict",
            position_size=200,
        )
        assert cfg.initial_capital == 500000.0
        assert cfg.slippage == 0.001
        assert cfg.execution_mode == "strict"
        assert cfg.position_size == 200

    def test_zero_initial_capital_raises(self):
        with pytest.raises(ValueError, match="初始资金必须大于0"):
            BacktestConfig(initial_capital=0)

    def test_negative_initial_capital_raises(self):
        with pytest.raises(ValueError, match="初始资金必须大于0"):
            BacktestConfig(initial_capital=-100)

    def test_negative_slippage_raises(self):
        with pytest.raises(ValueError, match="滑点必须在 0-1 之间"):
            BacktestConfig(slippage=-0.1)

    def test_slippage_above_one_raises(self):
        with pytest.raises(ValueError, match="滑点必须在 0-1 之间"):
            BacktestConfig(slippage=1.5)


# ══════════════════════════════════════════════════════════════════════════════
# 领域服务测试
# ══════════════════════════════════════════════════════════════════════════════


class TestBacktestService:
    """BacktestService 领域服务测试"""

    @pytest.fixture
    def service(self):
        return BacktestService()

    def test_create_backtest(self, service):
        bt = service.create_backtest(
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
        )
        assert bt.strategy_id == 1
        assert bt.name == "测试回测"
        assert bt.start_date == date(2024, 1, 1)
        assert bt.end_date == date(2024, 12, 31)
        assert bt.status == BacktestStatus.PENDING

    def test_create_backtest_with_custom_capital(self, service):
        bt = service.create_backtest(
            strategy_id=1,
            name="测试",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            initial_capital=500000.0,
            commission=0.0005,
        )
        assert bt.initial_capital == 500000.0
        assert bt.commission == 0.0005

    def test_start_backtest_emits_event(self, service):
        bt = Backtest(id=1, name="测试")
        service.start_backtest(bt)
        assert bt.status == BacktestStatus.RUNNING
        events = service.get_and_clear_events()
        assert len(events) == 1
        assert isinstance(events[0], BacktestStarted)
        assert events[0].backtest_id == 1
        assert events[0].strategy_id == 0

    def test_start_backtest_with_none_id(self, service):
        """id 为 None 时事件 backtest_id 取 0"""
        bt = Backtest(id=None, name="测试")
        service.start_backtest(bt)
        events = service.get_and_clear_events()
        assert events[0].backtest_id == 0

    def test_complete_backtest_emits_event(self, service):
        bt = Backtest(id=1, strategy_id=2, name="测试")
        result = {"summary": {"total_return": "15%", "sharpe_ratio": "1.5", "max_drawdown": "5%"}}
        service.complete_backtest(bt, result)
        assert bt.status == BacktestStatus.COMPLETED
        events = service.get_and_clear_events()
        assert len(events) == 1
        event = events[0]
        assert isinstance(event, BacktestCompleted)
        assert event.backtest_id == 1
        assert event.strategy_id == 2
        assert event.total_return == 0.15
        assert event.sharpe_ratio == 1.5
        assert event.max_drawdown == 0.05

    def test_fail_backtest_emits_event(self, service):
        bt = Backtest(id=1, name="测试")
        service.fail_backtest(bt, "数据加载失败")
        assert bt.status == BacktestStatus.FAILED
        events = service.get_and_clear_events()
        assert len(events) == 1
        assert isinstance(events[0], BacktestFailed)
        assert events[0].error_message == "数据加载失败"

    def test_report_progress(self, service):
        bt = Backtest(id=1, name="测试")
        service.report_progress(bt, progress=50.0, current_date="2024-06-01")
        events = service.get_and_clear_events()
        assert len(events) == 1
        assert isinstance(events[0], BacktestProgress)
        assert events[0].progress == 50.0
        assert events[0].current_date == "2024-06-01"

    def test_create_order_buy_market(self, service):
        bt = Backtest(id=1, name="测试")
        order = service.create_order(
            backtest=bt,
            stock_code="000001.SZ",
            side="buy",
            quantity=100,
            price=10.0,
            order_type="market",
        )
        assert order.backtest_id == 1
        assert order.stock_code == "000001.SZ"
        assert order.side == OrderSide.BUY
        assert order.order_type == OrderType.MARKET
        assert order.quantity == 100
        assert order.price == 10.0
        assert order.status == OrderStatus.PENDING

    def test_create_order_sell_limit(self, service):
        bt = Backtest(id=1, name="测试")
        order = service.create_order(
            backtest=bt,
            stock_code="000001.SZ",
            side="sell",
            quantity=100,
            price=10.5,
            order_type="limit",
        )
        assert order.side == OrderSide.SELL
        assert order.order_type == OrderType.LIMIT

    def test_fill_order_emits_event(self, service):
        order = Order(
            id=10,
            backtest_id=1,
            stock_code="000001.SZ",
            side=OrderSide.BUY,
            quantity=100,
        )
        service.fill_order(order, 10.5)
        assert order.status == OrderStatus.FILLED
        assert order.filled_quantity == 100
        assert order.price == 10.5
        events = service.get_and_clear_events()
        assert len(events) == 1
        event = events[0]
        assert isinstance(event, OrderFilled)
        assert event.order_id == 10
        assert event.backtest_id == 1
        assert event.stock_code == "000001.SZ"
        assert event.side == "buy"
        assert event.price == 10.5
        assert event.quantity == 100

    def test_calculate_position(self, service):
        pos = service.calculate_position(
            backtest_id=1,
            stock_code="000001.SZ",
            quantity=100,
            avg_cost=10.0,
            current_price=10.5,
            realized_pnl=200.0,
        )
        assert pos.backtest_id == 1
        assert pos.stock_code == "000001.SZ"
        assert pos.quantity == 100
        assert pos.avg_cost == 10.0
        assert pos.current_price == 10.5
        assert pos.realized_pnl == 200.0

    def test_get_and_clear_events_returns_copy(self, service):
        """get_and_clear_events 返回事件副本并清空内部列表"""
        bt = Backtest(id=1, name="测试")
        service.start_backtest(bt)
        service.report_progress(bt, 50.0, "2024-06-01")

        events1 = service.get_and_clear_events()
        assert len(events1) == 2

        events2 = service.get_and_clear_events()
        assert len(events2) == 0

    def test_multiple_operations_accumulate_events(self, service):
        bt = Backtest(id=1, name="测试")
        service.start_backtest(bt)
        service.report_progress(bt, 25.0, "2024-04-01")
        service.report_progress(bt, 75.0, "2024-09-01")
        service.complete_backtest(bt, {"summary": {"total_return": "10%"}})

        events = service.get_and_clear_events()
        assert len(events) == 4
        # 验证事件类型顺序
        assert isinstance(events[0], BacktestStarted)
        assert isinstance(events[1], BacktestProgress)
        assert isinstance(events[2], BacktestProgress)
        assert isinstance(events[3], BacktestCompleted)


# ══════════════════════════════════════════════════════════════════════════════
# 领域事件测试
# ══════════════════════════════════════════════════════════════════════════════


class TestDomainEvents:
    """领域事件测试"""

    def test_base_event_properties(self):
        event = DomainEvent()
        assert event.event_type == "DomainEvent"
        data = event.to_dict()
        assert "event_id" in data
        assert "event_type" in data
        assert "occurred_on" in data
        assert data["event_type"] == "DomainEvent"

    def test_backtest_started_to_dict(self):
        event = BacktestStarted(
            backtest_id=1,
            strategy_id=2,
            start_date="2024-01-01",
            end_date="2024-12-31",
        )
        assert event.event_type == "BacktestStarted"
        data = event.to_dict()
        assert data["backtest_id"] == 1
        assert data["strategy_id"] == 2
        assert data["start_date"] == "2024-01-01"
        assert data["end_date"] == "2024-12-31"

    def test_backtest_progress_to_dict(self):
        event = BacktestProgress(backtest_id=1, progress=50.0, current_date="2024-06-01")
        data = event.to_dict()
        assert data["progress"] == 50.0
        assert data["current_date"] == "2024-06-01"

    def test_backtest_completed_to_dict(self):
        event = BacktestCompleted(
            backtest_id=1,
            strategy_id=2,
            total_return=0.15,
            sharpe_ratio=1.5,
            max_drawdown=0.05,
        )
        data = event.to_dict()
        assert data["total_return"] == 0.15
        assert data["sharpe_ratio"] == 1.5
        assert data["max_drawdown"] == 0.05

    def test_backtest_failed_to_dict(self):
        event = BacktestFailed(backtest_id=1, error_message="超时")
        data = event.to_dict()
        assert data["error_message"] == "超时"

    def test_order_filled_to_dict(self):
        event = OrderFilled(
            backtest_id=1,
            order_id=2,
            stock_code="000001.SZ",
            side="buy",
            price=10.5,
            quantity=100,
        )
        data = event.to_dict()
        assert data["order_id"] == 2
        assert data["stock_code"] == "000001.SZ"
        assert data["side"] == "buy"
        assert data["price"] == 10.5
        assert data["quantity"] == 100

    def test_event_id_is_unique(self):
        e1 = DomainEvent()
        e2 = DomainEvent()
        assert e1.event_id != e2.event_id


# ══════════════════════════════════════════════════════════════════════════════
# 内存仓储测试
# ══════════════════════════════════════════════════════════════════════════════


class TestInMemoryBacktestRepository:
    """InMemoryBacktestRepository 测试"""

    @pytest.fixture
    def repo(self):
        return InMemoryBacktestRepository()

    def test_save_new_backtest_assigns_id(self, repo):
        bt = Backtest(name="测试")
        saved = repo.save(bt)
        assert saved.id is not None
        assert saved.id == 1

    def test_save_existing_backtest_keeps_id(self, repo):
        bt = Backtest(name="测试")
        repo.save(bt)
        bt_id = bt.id
        saved = repo.save(bt)
        assert saved.id == bt_id

    def test_get_by_id(self, repo):
        bt = Backtest(name="测试")
        repo.save(bt)
        fetched = repo.get_by_id(bt.id)
        assert fetched is bt

    def test_get_by_id_not_found(self, repo):
        assert repo.get_by_id(999) is None

    def test_list_with_pagination(self, repo):
        for i in range(5):
            repo.save(Backtest(name=f"测试{i}"))
        items, total = repo.list(page=1, page_size=2)
        assert total == 5
        assert len(items) == 2

        items_page2, _ = repo.list(page=2, page_size=2)
        assert len(items_page2) == 2

        items_page3, _ = repo.list(page=3, page_size=2)
        assert len(items_page3) == 1

    def test_list_filter_by_strategy_id(self, repo):
        repo.save(Backtest(strategy_id=1, name="A"))
        repo.save(Backtest(strategy_id=2, name="B"))
        repo.save(Backtest(strategy_id=1, name="C"))

        items, total = repo.list(strategy_id=1)
        assert total == 2
        assert all(item.strategy_id == 1 for item in items)

    def test_list_filter_by_status(self, repo):
        bt1 = Backtest(name="A")
        repo.save(bt1)
        bt2 = Backtest(name="B")
        bt2.start()
        repo.save(bt2)

        items, total = repo.list(status=BacktestStatus.RUNNING)
        assert total == 1
        assert items[0].status == BacktestStatus.RUNNING

    def test_delete(self, repo):
        bt = Backtest(name="测试")
        repo.save(bt)
        assert repo.delete(bt.id) is True
        assert repo.get_by_id(bt.id) is None

    def test_delete_not_found(self, repo):
        assert repo.delete(999) is False

    def test_update_status(self, repo):
        bt = Backtest(name="测试")
        repo.save(bt)
        result = repo.update_status(bt.id, BacktestStatus.RUNNING)
        assert result is True
        assert repo.get_by_id(bt.id).status == BacktestStatus.RUNNING

    def test_update_status_not_found(self, repo):
        assert repo.update_status(999, BacktestStatus.RUNNING) is False


class TestInMemoryOrderRepository:
    """InMemoryOrderRepository 测试"""

    @pytest.fixture
    def repo(self):
        return InMemoryOrderRepository()

    def test_save_new_order(self, repo):
        order = Order(stock_code="000001.SZ", quantity=100)
        saved = repo.save(order)
        assert saved.id == 1

    def test_get_by_id(self, repo):
        order = Order(stock_code="000001.SZ", quantity=100)
        repo.save(order)
        assert repo.get_by_id(order.id) is order

    def test_get_by_id_not_found(self, repo):
        assert repo.get_by_id(999) is None

    def test_list_by_backtest_pagination(self, repo):
        for i in range(60):
            repo.save(Order(backtest_id=1, stock_code=f"{i:06d}.SZ", quantity=100))
        items, total = repo.list_by_backtest(backtest_id=1, page=1, page_size=50)
        assert total == 60
        assert len(items) == 50

    def test_list_by_backtest_with_stock_filter(self, repo):
        repo.save(Order(backtest_id=1, stock_code="000001.SZ", quantity=100))
        repo.save(Order(backtest_id=1, stock_code="000002.SZ", quantity=200))
        repo.save(Order(backtest_id=1, stock_code="000001.SZ", quantity=50))

        items, total = repo.list_by_backtest(backtest_id=1, stock_code="000001.SZ")
        assert total == 2
        assert all(o.stock_code == "000001.SZ" for o in items)

    def test_list_by_backtest_empty(self, repo):
        items, total = repo.list_by_backtest(backtest_id=999)
        assert total == 0
        assert items == []
