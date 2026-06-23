"""
回测模块 - 领域层测试

测试回测上下文的领域实体、值对象和领域服务。
"""

from datetime import date
from decimal import Decimal

from backend.src.apps.backtest.domain.entities import (
    Backtest,
    BacktestStatus,
    Order,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
)
from backend.src.apps.backtest.domain.services import BacktestService
from backend.src.apps.backtest.domain.value_objects import BacktestConfig, Commission, Percent


class TestBacktestStatus:
    """测试回测状态枚举"""

    def test_status_values(self):
        assert BacktestStatus.PENDING.value == "pending"
        assert BacktestStatus.RUNNING.value == "running"
        assert BacktestStatus.COMPLETED.value == "completed"
        assert BacktestStatus.FAILED.value == "failed"
        assert BacktestStatus.CANCELLED.value == "cancelled"


class TestBacktestEntity:
    """测试回测实体"""

    def test_create_backtest(self):
        """测试创建回测"""
        backtest = Backtest(
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            initial_capital=1000000.0,
            commission=0.0003,
        )

        assert backtest.strategy_id == 1
        assert backtest.name == "测试回测"
        assert backtest.status == BacktestStatus.PENDING
        assert backtest.initial_capital == 1000000.0

    def test_start_backtest(self):
        """测试开始回测"""
        backtest = Backtest(name="测试")
        backtest.start()
        assert backtest.status == BacktestStatus.RUNNING

    def test_complete_backtest(self):
        """测试完成回测"""
        backtest = Backtest(name="测试")
        result = {"summary": {"total_return": "15%"}}
        backtest.complete(result)
        assert backtest.status == BacktestStatus.COMPLETED
        assert backtest.result == result

    def test_fail_backtest(self):
        """测试回测失败"""
        backtest = Backtest(name="测试")
        backtest.fail("测试错误")
        assert backtest.status == BacktestStatus.FAILED
        assert backtest.result["error"] == "测试错误"

    def test_cancel_backtest(self):
        """测试取消回测"""
        backtest = Backtest(name="测试")
        backtest.cancel()
        assert backtest.status == BacktestStatus.CANCELLED

    def test_cancel_running_backtest(self):
        """测试取消运行中的回测"""
        backtest = Backtest(name="测试")
        backtest.start()
        backtest.cancel()
        assert backtest.status == BacktestStatus.CANCELLED

    def test_extract_metrics(self):
        """测试提取回测指标"""
        backtest = Backtest(name="测试")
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
        backtest.complete(result)
        assert backtest.final_value == 1150000.0
        assert backtest.total_return == 0.15
        assert backtest.annual_return == 0.075
        assert backtest.sharpe_ratio == 1.2
        assert backtest.max_drawdown == 0.08
        assert backtest.win_rate == 0.55
        assert backtest.profit_loss_ratio == 1.8
        assert backtest.total_trades == 120

    def test_to_dict(self):
        """测试转换为字典"""
        backtest = Backtest(
            id=1,
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
        )
        data = backtest.to_dict()
        assert data["id"] == 1
        assert data["name"] == "测试回测"
        assert data["status"] == "pending"


class TestOrderEntity:
    """测试订单实体"""

    def test_create_order(self):
        """测试创建订单"""
        order = Order(
            backtest_id=1,
            stock_code="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            price=10.0,
            quantity=100,
        )
        assert order.stock_code == "000001.SZ"
        assert order.side == OrderSide.BUY
        assert order.status == OrderStatus.PENDING

    def test_fill_order(self):
        """测试成交订单"""
        order = Order(
            backtest_id=1,
            stock_code="000001.SZ",
            side=OrderSide.BUY,
            quantity=100,
        )
        order.fill(100, 10.5)
        assert order.filled_quantity == 100
        assert order.price == 10.5
        assert order.status == OrderStatus.FILLED

    def test_cancel_pending_order(self):
        """测试取消待成交订单"""
        order = Order(status=OrderStatus.PENDING)
        order.cancel()
        assert order.status == OrderStatus.CANCELLED

    def test_is_buy(self):
        """测试买入订单判断"""
        order = Order(side=OrderSide.BUY)
        assert order.is_buy is True
        assert order.is_sell is False

    def test_is_sell(self):
        """测试卖出订单判断"""
        order = Order(side=OrderSide.SELL)
        assert order.is_sell is True
        assert order.is_buy is False

    def test_to_dict(self):
        """测试转换为字典"""
        order = Order(
            id=1,
            backtest_id=1,
            stock_code="000001.SZ",
            side=OrderSide.BUY,
            price=10.0,
            quantity=100,
        )
        data = order.to_dict()
        assert data["id"] == 1
        assert data["side"] == "buy"


class TestPositionEntity:
    """测试持仓实体"""

    def test_create_position(self):
        """测试创建持仓"""
        position = Position(
            backtest_id=1,
            stock_code="000001.SZ",
            quantity=100,
            avg_cost=10.0,
            current_price=10.5,
        )
        assert position.stock_code == "000001.SZ"
        assert position.quantity == 100
        assert position.avg_cost == 10.0

    def test_market_value(self):
        """测试市值计算"""
        position = Position(
            quantity=100,
            current_price=10.5,
        )
        assert position.market_value == 1050.0

    def test_unrealized_pnl(self):
        """测试浮动盈亏"""
        position = Position(
            quantity=100,
            avg_cost=10.0,
            current_price=10.5,
        )
        assert position.unrealized_pnl == 50.0

    def test_unrealized_pnl_rate(self):
        """测试浮动盈亏率"""
        position = Position(
            quantity=100,
            avg_cost=10.0,
            current_price=11.0,
        )
        assert position.unrealized_pnl_rate == 0.1

    def test_to_dict(self):
        """测试转换为字典"""
        position = Position(
            backtest_id=1,
            stock_code="000001.SZ",
            quantity=100,
            avg_cost=10.0,
            current_price=10.5,
        )
        data = position.to_dict()
        assert data["stock_code"] == "000001.SZ"
        assert data["market_value"] == 1050.0


class TestBacktestService:
    """测试回测领域服务"""

    def test_create_backtest(self):
        """测试创建回测"""
        service = BacktestService()
        backtest = service.create_backtest(
            strategy_id=1,
            name="测试回测",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
        )
        assert backtest.name == "测试回测"
        assert backtest.status == BacktestStatus.PENDING

    def test_start_backtest(self):
        """测试开始回测"""
        service = BacktestService()
        backtest = Backtest(name="测试")
        service.start_backtest(backtest)
        assert backtest.status == BacktestStatus.RUNNING

    def test_complete_backtest(self):
        """测试完成回测"""
        service = BacktestService()
        backtest = Backtest(name="测试")
        result = {"summary": {"total_return": "15%"}}
        service.complete_backtest(backtest, result)
        assert backtest.status == BacktestStatus.COMPLETED

    def test_fail_backtest(self):
        """测试回测失败"""
        service = BacktestService()
        backtest = Backtest(name="测试")
        service.fail_backtest(backtest, "测试错误")
        assert backtest.status == BacktestStatus.FAILED

    def test_create_order(self):
        """测试创建订单"""
        service = BacktestService()
        backtest = Backtest(id=1, name="测试")
        order = service.create_order(
            backtest=backtest,
            stock_code="000001.SZ",
            side="buy",
            quantity=100,
            price=10.0,
        )
        assert order.stock_code == "000001.SZ"
        assert order.side == OrderSide.BUY

    def test_fill_order(self):
        """测试成交订单"""
        service = BacktestService()
        order = Order(
            backtest_id=1,
            stock_code="000001.SZ",
            side=OrderSide.BUY,
            quantity=100,
        )
        service.fill_order(order, 10.5)
        assert order.status == OrderStatus.FILLED
        assert order.price == 10.5

    def test_calculate_position(self):
        """测试计算持仓"""
        service = BacktestService()
        position = service.calculate_position(
            backtest_id=1,
            stock_code="000001.SZ",
            quantity=100,
            avg_cost=10.0,
            current_price=10.5,
        )
        assert position.quantity == 100
        assert position.avg_cost == 10.0

    def test_get_and_clear_events(self):
        """测试获取并清除事件"""
        service = BacktestService()
        backtest = Backtest(id=1, name="测试")
        service.start_backtest(backtest)
        events = service.get_and_clear_events()
        assert len(events) == 1
        assert events[0].backtest_id == 1


class TestValueObjects:
    """测试值对象"""

    def test_percent(self):
        """测试百分比值对象"""
        p = Percent(0.15)
        assert p.value == Decimal("0.15")
        assert str(p) == "15.00%"

    def test_commission(self):
        """测试佣金值对象"""
        c = Commission(0.0003)
        assert c.rate == Decimal("0.0003")
        # 佣金 = 10000 * 0.0003 = 3.0，但最低佣金是 5.0
        assert c.calculate(10000) == 5.0

    def test_backtest_config(self):
        """测试回测配置值对象"""
        config = BacktestConfig(
            initial_capital=1000000.0,
            commission=Commission(0.0003),
            slippage=0.0,
        )
        assert config.initial_capital == 1000000.0
        assert config.commission.rate == Decimal("0.0003")
