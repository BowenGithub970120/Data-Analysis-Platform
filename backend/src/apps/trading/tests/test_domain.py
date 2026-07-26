"""交易模块 - 领域层测试

覆盖 backend/src/apps/trading/domain/ 下的：
- entities.py (Order, Position 实体 + 枚举)
- value_objects.py (PriceLevel, Quantity, ExecutionConfig)
- services.py (TradingService 领域服务)
- repositories.py (仓储接口)
- infrastructure/repositories.py (InMemory 仓储实现)
"""

from datetime import datetime
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from backend.src.apps.trading.domain.entities import (
    Order,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
)
from backend.src.apps.trading.domain.repositories import (
    OrderRepository,
    PositionRepository,
)
from backend.src.apps.trading.domain.services import TradingService
from backend.src.apps.trading.domain.value_objects import (
    ExecutionConfig,
    PriceLevel,
    Quantity,
)
from backend.src.apps.trading.infrastructure.repositories import (
    InMemoryOrderRepository,
    InMemoryPositionRepository,
)


# ══════════════════════════════════════════════════════════════════════════════
# 枚举测试
# ══════════════════════════════════════════════════════════════════════════════


class TestOrderStatus:
    """OrderStatus 枚举测试"""

    def test_values(self):
        assert OrderStatus.PENDING.value == "pending"
        assert OrderStatus.SUBMITTED.value == "submitted"
        assert OrderStatus.PARTIAL_FILLED.value == "partial_filled"
        assert OrderStatus.FILLED.value == "filled"
        assert OrderStatus.CANCELLED.value == "cancelled"
        assert OrderStatus.REJECTED.value == "rejected"

    def test_from_value(self):
        assert OrderStatus("pending") == OrderStatus.PENDING
        assert OrderStatus("filled") == OrderStatus.FILLED

    def test_all_statuses(self):
        statuses = list(OrderStatus)
        assert len(statuses) == 6


class TestOrderSide:
    """OrderSide 枚举测试"""

    def test_values(self):
        assert OrderSide.BUY.value == "buy"
        assert OrderSide.SELL.value == "sell"

    def test_from_value(self):
        assert OrderSide("buy") == OrderSide.BUY
        assert OrderSide("sell") == OrderSide.SELL


class TestOrderType:
    """OrderType 枚举测试"""

    def test_values(self):
        assert OrderType.MARKET.value == "market"
        assert OrderType.LIMIT.value == "limit"
        assert OrderType.STOP.value == "stop"
        assert OrderType.STOP_LIMIT.value == "stop_limit"

    def test_from_value(self):
        assert OrderType("market") == OrderType.MARKET
        assert OrderType("limit") == OrderType.LIMIT


# ══════════════════════════════════════════════════════════════════════════════
# Order 实体测试
# ══════════════════════════════════════════════════════════════════════════════


class TestOrderEntity:
    """Order 聚合根测试"""

    def test_default_construction(self):
        """默认构造：使用默认值"""
        order = Order()
        assert order.id is None
        assert order.symbol == ""
        assert order.side == OrderSide.BUY
        assert order.order_type == OrderType.MARKET
        assert order.price == 0.0
        assert order.quantity == 0
        assert order.filled_quantity == 0
        assert order.status == OrderStatus.PENDING
        assert order.created_at is not None
        assert order.updated_at is not None

    def test_construction_with_values(self):
        """带值构造"""
        order = Order(
            id=1,
            symbol="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            price=10.5,
            quantity=100,
        )
        assert order.id == 1
        assert order.symbol == "000001.SZ"
        assert order.side == OrderSide.BUY
        assert order.order_type == OrderType.LIMIT
        assert order.price == 10.5
        assert order.quantity == 100
        assert order.filled_quantity == 0
        assert order.status == OrderStatus.PENDING

    def test_remaining_quantity(self):
        """剩余数量计算"""
        order = Order(quantity=100, filled_quantity=30)
        assert order.remaining_quantity == 70

    def test_remaining_quantity_no_fill(self):
        """未成交时剩余数量等于委托数量"""
        order = Order(quantity=100, filled_quantity=0)
        assert order.remaining_quantity == 100

    def test_is_completed_pending(self):
        """PENDING 状态未完成"""
        order = Order(status=OrderStatus.PENDING)
        assert order.is_completed is False

    def test_is_completed_submitted(self):
        """SUBMITTED 状态未完成"""
        order = Order(status=OrderStatus.SUBMITTED)
        assert order.is_completed is False

    def test_is_completed_partial_filled(self):
        """PARTIAL_FILLED 状态未完成"""
        order = Order(status=OrderStatus.PARTIAL_FILLED)
        assert order.is_completed is False

    def test_is_completed_filled(self):
        """FILLED 状态已完成"""
        order = Order(status=OrderStatus.FILLED)
        assert order.is_completed is True

    def test_is_completed_cancelled(self):
        """CANCELLED 状态已完成"""
        order = Order(status=OrderStatus.CANCELLED)
        assert order.is_completed is True

    def test_is_completed_rejected(self):
        """REJECTED 状态已完成"""
        order = Order(status=OrderStatus.REJECTED)
        assert order.is_completed is True

    def test_submit(self):
        """提交订单：状态变为 SUBMITTED"""
        order = Order(status=OrderStatus.PENDING)
        old_updated = order.updated_at
        order.submit()
        assert order.status == OrderStatus.SUBMITTED
        assert order.updated_at >= old_updated

    def test_fill_partial(self):
        """部分成交"""
        order = Order(quantity=100, filled_quantity=0, status=OrderStatus.SUBMITTED)
        order.fill(30, 10.5)
        assert order.filled_quantity == 30
        assert order.price == 10.5
        assert order.status == OrderStatus.PARTIAL_FILLED

    def test_fill_complete(self):
        """全部成交"""
        order = Order(quantity=100, filled_quantity=0, status=OrderStatus.SUBMITTED)
        order.fill(100, 10.5)
        assert order.filled_quantity == 100
        assert order.price == 10.5
        assert order.status == OrderStatus.FILLED

    def test_fill_multiple_times(self):
        """多次成交累计"""
        order = Order(quantity=100, filled_quantity=0, status=OrderStatus.SUBMITTED)
        order.fill(30, 10.0)
        assert order.filled_quantity == 30
        assert order.status == OrderStatus.PARTIAL_FILLED
        order.fill(50, 10.5)
        assert order.filled_quantity == 80
        assert order.status == OrderStatus.PARTIAL_FILLED
        order.fill(20, 10.8)
        assert order.filled_quantity == 100
        assert order.status == OrderStatus.FILLED

    def test_cancel_from_pending(self):
        """从 PENDING 取消"""
        order = Order(status=OrderStatus.PENDING)
        order.cancel()
        assert order.status == OrderStatus.CANCELLED

    def test_cancel_from_submitted(self):
        """从 SUBMITTED 取消"""
        order = Order(status=OrderStatus.SUBMITTED)
        order.cancel()
        assert order.status == OrderStatus.CANCELLED

    def test_cancel_from_filled_fails(self):
        """FILLED 状态无法取消"""
        order = Order(status=OrderStatus.FILLED)
        order.cancel()
        # 已完成状态不会被取消
        assert order.status == OrderStatus.FILLED

    def test_cancel_from_cancelled_fails(self):
        """CANCELLED 状态无法再次取消"""
        order = Order(status=OrderStatus.CANCELLED)
        order.cancel()
        assert order.status == OrderStatus.CANCELLED

    def test_reject(self):
        """拒绝订单"""
        order = Order(status=OrderStatus.PENDING)
        order.reject("资金不足")
        assert order.status == OrderStatus.REJECTED

    def test_to_dict(self):
        """转换为字典"""
        order = Order(
            id=1,
            symbol="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            price=10.5,
            quantity=100,
            filled_quantity=30,
            status=OrderStatus.PARTIAL_FILLED,
        )
        d = order.to_dict()
        assert d["id"] == 1
        assert d["symbol"] == "000001.SZ"
        assert d["side"] == "buy"
        assert d["order_type"] == "limit"
        assert d["price"] == 10.5
        assert d["quantity"] == 100
        assert d["filled_quantity"] == 30
        assert d["remaining_quantity"] == 70
        assert d["status"] == "partial_filled"
        assert d["is_completed"] is False
        assert "created_at" in d
        assert "updated_at" in d


# ══════════════════════════════════════════════════════════════════════════════
# Position 实体测试
# ══════════════════════════════════════════════════════════════════════════════


class TestPositionEntity:
    """Position 持仓实体测试"""

    def test_default_construction(self):
        """默认构造"""
        pos = Position()
        assert pos.symbol == ""
        assert pos.quantity == 0
        assert pos.avg_cost == 0.0
        assert pos.current_price == 0.0

    def test_construction_with_values(self):
        """带值构造"""
        pos = Position(symbol="000001.SZ", quantity=100, avg_cost=10.5, current_price=11.0)
        assert pos.symbol == "000001.SZ"
        assert pos.quantity == 100
        assert pos.avg_cost == 10.5
        assert pos.current_price == 11.0

    def test_market_value(self):
        """市值计算"""
        pos = Position(quantity=100, current_price=10.5)
        assert pos.market_value == 1050.0

    def test_market_value_zero(self):
        """零持仓市值"""
        pos = Position(quantity=0, current_price=10.5)
        assert pos.market_value == 0.0

    def test_cost(self):
        """成本计算"""
        pos = Position(quantity=100, avg_cost=10.5)
        assert pos.cost == 1050.0

    def test_cost_zero(self):
        """零持仓成本"""
        pos = Position(quantity=0, avg_cost=10.5)
        assert pos.cost == 0.0

    def test_unrealized_pnl_positive(self):
        """浮动盈利"""
        pos = Position(quantity=100, avg_cost=10.0, current_price=12.0)
        assert pos.unrealized_pnl == 200.0

    def test_unrealized_pnl_negative(self):
        """浮动亏损"""
        pos = Position(quantity=100, avg_cost=10.0, current_price=8.0)
        assert pos.unrealized_pnl == -200.0

    def test_unrealized_pnl_zero(self):
        """浮动盈亏为零"""
        pos = Position(quantity=100, avg_cost=10.0, current_price=10.0)
        assert pos.unrealized_pnl == 0.0

    def test_unrealized_pnl_rate_positive(self):
        """浮动盈亏率（正）"""
        pos = Position(quantity=100, avg_cost=10.0, current_price=12.0)
        assert pos.unrealized_pnl_rate == pytest.approx(0.2)

    def test_unrealized_pnl_rate_negative(self):
        """浮动盈亏率（负）"""
        pos = Position(quantity=100, avg_cost=10.0, current_price=8.0)
        assert pos.unrealized_pnl_rate == pytest.approx(-0.2)

    def test_unrealized_pnl_rate_zero_cost(self):
        """成本为零时盈亏率为 0"""
        pos = Position(quantity=0, avg_cost=0, current_price=10.0)
        assert pos.unrealized_pnl_rate == 0.0


# ══════════════════════════════════════════════════════════════════════════════
# 值对象测试
# ══════════════════════════════════════════════════════════════════════════════


class TestPriceLevel:
    """PriceLevel 价格水平值对象测试"""

    def test_create_from_decimal(self):
        """从 Decimal 创建"""
        pl = PriceLevel(Decimal("10.50"))
        assert pl.value == Decimal("10.50")

    def test_create_from_float(self):
        """从 float 创建"""
        pl = PriceLevel(10.5)
        assert pl.value == Decimal("10.5")

    def test_create_from_int(self):
        """从 int 创建"""
        pl = PriceLevel(10)
        assert pl.value == Decimal("10")

    def test_create_from_str(self):
        """从 str 创建"""
        pl = PriceLevel("10.50")
        assert pl.value == Decimal("10.50")

    def test_zero_price_raises(self):
        """零价格抛异常"""
        with pytest.raises(ValueError, match="价格必须大于0"):
            PriceLevel(0)

    def test_negative_price_raises(self):
        """负价格抛异常"""
        with pytest.raises(ValueError, match="价格必须大于0"):
            PriceLevel(-10.5)

    def test_invalid_value_raises(self):
        """无效值抛异常"""
        with pytest.raises(ValueError, match="无效的价格水平值"):
            PriceLevel("invalid")

    def test_str_representation(self):
        """字符串表示"""
        pl = PriceLevel(10.5)
        assert str(pl) == "¥10.50"

    def test_repr_representation(self):
        """repr 表示"""
        pl = PriceLevel(Decimal("10.5"))
        assert "PriceLevel" in repr(pl)

    def test_equality(self):
        """相等比较"""
        pl1 = PriceLevel(10.5)
        pl2 = PriceLevel(10.5)
        pl3 = PriceLevel(11.0)
        assert pl1 == pl2
        assert pl1 != pl3

    def test_equality_with_non_pricelevel(self):
        """与非 PriceLevel 比较返回 NotImplemented"""
        pl = PriceLevel(10.5)
        assert (pl == 10.5) is NotImplemented or (pl == 10.5) is False

    def test_less_than(self):
        """小于比较"""
        pl1 = PriceLevel(10.0)
        pl2 = PriceLevel(11.0)
        assert pl1 < pl2
        assert not (pl2 < pl1)

    def test_less_equal(self):
        """小于等于比较"""
        pl1 = PriceLevel(10.0)
        pl2 = PriceLevel(10.0)
        pl3 = PriceLevel(11.0)
        assert pl1 <= pl2
        assert pl1 <= pl3

    def test_greater_than(self):
        """大于比较"""
        pl1 = PriceLevel(11.0)
        pl2 = PriceLevel(10.0)
        assert pl1 > pl2
        assert not (pl2 > pl1)

    def test_greater_equal(self):
        """大于等于比较"""
        pl1 = PriceLevel(11.0)
        pl2 = PriceLevel(11.0)
        pl3 = PriceLevel(10.0)
        assert pl1 >= pl2
        assert pl1 >= pl3

    def test_addition(self):
        """加法"""
        pl1 = PriceLevel(10.0)
        pl2 = PriceLevel(5.0)
        result = pl1 + pl2
        assert result.value == Decimal("15.0")
        assert isinstance(result, PriceLevel)

    def test_subtraction(self):
        """减法"""
        pl1 = PriceLevel(10.0)
        pl2 = PriceLevel(3.0)
        result = pl1 - pl2
        assert result.value == Decimal("7.0")
        assert isinstance(result, PriceLevel)

    def test_to_float(self):
        """转 float"""
        pl = PriceLevel(10.5)
        assert pl.to_float() == 10.5

    def test_from_float(self):
        """从 float 创建类方法"""
        pl = PriceLevel.from_float(10.5)
        assert pl.value == Decimal("10.5")

    def test_frozen(self):
        """frozen dataclass 不可变"""
        pl = PriceLevel(10.5)
        with pytest.raises(AttributeError):
            pl.value = 20.0


class TestQuantity:
    """Quantity 交易数量值对象测试"""

    def test_create_valid(self):
        """创建有效数量"""
        q = Quantity(100)
        assert q.value == 100

    def test_create_zero_raises(self):
        """零数量抛异常"""
        with pytest.raises(ValueError, match="交易数量必须为正整数"):
            Quantity(0)

    def test_create_negative_raises(self):
        """负数量抛异常"""
        with pytest.raises(ValueError, match="交易数量必须为正整数"):
            Quantity(-10)

    def test_create_float_raises(self):
        """浮点数抛异常"""
        with pytest.raises(ValueError, match="交易数量必须是整数"):
            Quantity(10.5)

    def test_str_representation(self):
        """字符串表示"""
        q = Quantity(100)
        assert str(q) == "100股"

    def test_repr_representation(self):
        """repr 表示"""
        q = Quantity(100)
        assert "Quantity" in repr(q)

    def test_equality(self):
        """相等比较"""
        q1 = Quantity(100)
        q2 = Quantity(100)
        q3 = Quantity(200)
        assert q1 == q2
        assert q1 != q3

    def test_less_than(self):
        """小于比较"""
        q1 = Quantity(50)
        q2 = Quantity(100)
        assert q1 < q2

    def test_to_int(self):
        """转 int"""
        q = Quantity(100)
        assert q.to_int() == 100

    def test_from_int(self):
        """从 int 创建类方法"""
        q = Quantity.from_int(100)
        assert q.value == 100

    def test_frozen(self):
        """frozen dataclass 不可变"""
        q = Quantity(100)
        with pytest.raises(AttributeError):
            q.value = 200


class TestExecutionConfig:
    """ExecutionConfig 执行配置值对象测试"""

    def test_default_values(self):
        """默认值"""
        cfg = ExecutionConfig()
        assert cfg.slippage == 0.001
        assert cfg.commission_rate == 0.0003
        assert cfg.min_commission == 5.0
        assert cfg.allow_partial is True

    def test_custom_values(self):
        """自定义值"""
        cfg = ExecutionConfig(slippage=0.002, commission_rate=0.0005, min_commission=10.0, allow_partial=False)
        assert cfg.slippage == 0.002
        assert cfg.commission_rate == 0.0005
        assert cfg.min_commission == 10.0
        assert cfg.allow_partial is False

    def test_slippage_too_high_raises(self):
        """滑点超范围抛异常"""
        with pytest.raises(ValueError, match="滑点必须在0-1之间"):
            ExecutionConfig(slippage=1.5)

    def test_slippage_negative_raises(self):
        """滑点为负抛异常"""
        with pytest.raises(ValueError, match="滑点必须在0-1之间"):
            ExecutionConfig(slippage=-0.1)

    def test_commission_rate_too_high_raises(self):
        """佣金费率超范围抛异常"""
        with pytest.raises(ValueError, match="佣金费率必须在0-1之间"):
            ExecutionConfig(commission_rate=1.5)

    def test_commission_rate_negative_raises(self):
        """佣金费率为负抛异常"""
        with pytest.raises(ValueError, match="佣金费率必须在0-1之间"):
            ExecutionConfig(commission_rate=-0.1)

    def test_min_commission_negative_raises(self):
        """最低佣金为负抛异常"""
        with pytest.raises(ValueError, match="最低佣金不能为负数"):
            ExecutionConfig(min_commission=-5.0)

    def test_effective_commission_above_min(self):
        """佣金按费率计算（高于最低佣金）"""
        cfg = ExecutionConfig(commission_rate=0.001, min_commission=5.0)
        commission = cfg.effective_commission(10000.0)
        assert commission == 10.0  # 10000 * 0.001 = 10 > 5

    def test_effective_commission_below_min(self):
        """佣金按最低佣金计算（低于最低佣金）"""
        cfg = ExecutionConfig(commission_rate=0.0001, min_commission=5.0)
        commission = cfg.effective_commission(1000.0)
        assert commission == 5.0  # 1000 * 0.0001 = 0.1 < 5

    def test_effective_commission_at_boundary(self):
        """佣金边界（等于最低佣金）"""
        cfg = ExecutionConfig(commission_rate=0.001, min_commission=5.0)
        commission = cfg.effective_commission(5000.0)
        assert commission == 5.0  # 5000 * 0.001 = 5 = min

    def test_apply_slippage_buy(self):
        """买入滑点：价格上浮"""
        cfg = ExecutionConfig(slippage=0.001)
        effective_price = cfg.apply_slippage(100.0, "BUY")
        assert effective_price == pytest.approx(100.1)

    def test_apply_slippage_sell(self):
        """卖出滑点：价格下浮"""
        cfg = ExecutionConfig(slippage=0.001)
        effective_price = cfg.apply_slippage(100.0, "SELL")
        assert effective_price == pytest.approx(99.9)

    def test_apply_slippage_buy_lowercase(self):
        """买入滑点（小写）"""
        cfg = ExecutionConfig(slippage=0.01)
        effective_price = cfg.apply_slippage(100.0, "buy")
        assert effective_price == pytest.approx(101.0)

    def test_apply_slippage_zero(self):
        """零滑点"""
        cfg = ExecutionConfig(slippage=0.0)
        assert cfg.apply_slippage(100.0, "BUY") == 100.0
        assert cfg.apply_slippage(100.0, "SELL") == 100.0

    def test_frozen(self):
        """frozen dataclass 不可变"""
        cfg = ExecutionConfig()
        with pytest.raises(AttributeError):
            cfg.slippage = 0.5


# ══════════════════════════════════════════════════════════════════════════════
# 仓储接口测试
# ══════════════════════════════════════════════════════════════════════════════


class TestOrderRepositoryInterface:
    """OrderRepository 抽象接口测试"""

    def test_cannot_instantiate_abstract(self):
        """不能实例化抽象类"""
        with pytest.raises(TypeError):
            OrderRepository()

    def test_abstract_methods_exist(self):
        """抽象方法存在"""
        assert hasattr(OrderRepository, "save")
        assert hasattr(OrderRepository, "get_by_id")
        assert hasattr(OrderRepository, "list_by_symbol")
        assert hasattr(OrderRepository, "list_active")


class TestPositionRepositoryInterface:
    """PositionRepository 抽象接口测试"""

    def test_cannot_instantiate_abstract(self):
        """不能实例化抽象类"""
        with pytest.raises(TypeError):
            PositionRepository()

    def test_abstract_methods_exist(self):
        """抽象方法存在"""
        assert hasattr(PositionRepository, "save")
        assert hasattr(PositionRepository, "get_by_symbol")
        assert hasattr(PositionRepository, "list_all")


# ══════════════════════════════════════════════════════════════════════════════
# InMemory 仓储实现测试
# ══════════════════════════════════════════════════════════════════════════════


class TestInMemoryOrderRepository:
    """InMemoryOrderRepository 内存仓储测试"""

    @pytest.fixture
    def repo(self):
        return InMemoryOrderRepository()

    def test_save_new_order(self, repo):
        """保存新订单：自动分配 ID"""
        order = Order(symbol="000001.SZ", quantity=100)
        saved = repo.save(order)
        assert saved.id is not None
        assert saved.id == 1

    def test_save_multiple_orders(self, repo):
        """保存多个订单：ID 递增"""
        order1 = Order(symbol="000001.SZ", quantity=100)
        order2 = Order(symbol="000002.SZ", quantity=200)
        repo.save(order1)
        repo.save(order2)
        assert order1.id == 1
        assert order2.id == 2

    def test_save_update_existing(self, repo):
        """更新已有订单"""
        order = Order(symbol="000001.SZ", quantity=100, status=OrderStatus.PENDING)
        repo.save(order)
        order.status = OrderStatus.SUBMITTED
        repo.save(order)
        retrieved = repo.get_by_id(order.id)
        assert retrieved.status == OrderStatus.SUBMITTED

    def test_get_by_id_exists(self, repo):
        """根据 ID 查询：存在"""
        order = Order(symbol="000001.SZ", quantity=100)
        repo.save(order)
        retrieved = repo.get_by_id(order.id)
        assert retrieved is not None
        assert retrieved.symbol == "000001.SZ"

    def test_get_by_id_not_exists(self, repo):
        """根据 ID 查询：不存在"""
        assert repo.get_by_id(999) is None

    def test_list_by_symbol(self, repo):
        """根据标的查询"""
        order1 = Order(symbol="000001.SZ", quantity=100)
        order2 = Order(symbol="000002.SZ", quantity=200)
        order3 = Order(symbol="000001.SZ", quantity=50)
        repo.save(order1)
        repo.save(order2)
        repo.save(order3)
        result = repo.list_by_symbol("000001.SZ")
        assert len(result) == 2

    def test_list_by_symbol_with_status(self, repo):
        """根据标的+状态查询"""
        order1 = Order(symbol="000001.SZ", quantity=100, status=OrderStatus.SUBMITTED)
        order2 = Order(symbol="000001.SZ", quantity=200, status=OrderStatus.FILLED)
        repo.save(order1)
        repo.save(order2)
        result = repo.list_by_symbol("000001.SZ", OrderStatus.SUBMITTED)
        assert len(result) == 1
        assert result[0].status == OrderStatus.SUBMITTED

    def test_list_by_symbol_empty(self, repo):
        """查询不存在的标的"""
        result = repo.list_by_symbol("999999.SZ")
        assert result == []

    def test_list_active(self, repo):
        """查询活跃订单"""
        order1 = Order(symbol="000001.SZ", quantity=100, status=OrderStatus.SUBMITTED)
        order2 = Order(symbol="000002.SZ", quantity=200, status=OrderStatus.FILLED)
        order3 = Order(symbol="000003.SZ", quantity=50, status=OrderStatus.PENDING)
        repo.save(order1)
        repo.save(order2)
        repo.save(order3)
        active = repo.list_active()
        assert len(active) == 2
        symbols = [o.symbol for o in active]
        assert "000001.SZ" in symbols
        assert "000003.SZ" in symbols
        assert "000002.SZ" not in symbols


class TestInMemoryPositionRepository:
    """InMemoryPositionRepository 内存仓储测试"""

    @pytest.fixture
    def repo(self):
        return InMemoryPositionRepository()

    def test_save_new(self, repo):
        """保存新持仓"""
        pos = Position(symbol="000001.SZ", quantity=100, avg_cost=10.0)
        saved = repo.save(pos)
        assert saved is not None

    def test_save_update_existing(self, repo):
        """更新已有持仓"""
        pos = Position(symbol="000001.SZ", quantity=100, avg_cost=10.0)
        repo.save(pos)
        pos.quantity = 200
        repo.save(pos)
        retrieved = repo.get_by_symbol("000001.SZ")
        assert retrieved.quantity == 200

    def test_get_by_symbol_exists(self, repo):
        """根据标的查询：存在"""
        pos = Position(symbol="000001.SZ", quantity=100, avg_cost=10.0)
        repo.save(pos)
        retrieved = repo.get_by_symbol("000001.SZ")
        assert retrieved is not None
        assert retrieved.quantity == 100

    def test_get_by_symbol_not_exists(self, repo):
        """根据标的查询：不存在"""
        assert repo.get_by_symbol("999999.SZ") is None

    def test_list_all(self, repo):
        """查询所有持仓（只返回数量>0的）"""
        pos1 = Position(symbol="000001.SZ", quantity=100, avg_cost=10.0)
        pos2 = Position(symbol="000002.SZ", quantity=0, avg_cost=0)
        pos3 = Position(symbol="000003.SZ", quantity=50, avg_cost=20.0)
        repo.save(pos1)
        repo.save(pos2)
        repo.save(pos3)
        all_positions = repo.list_all()
        assert len(all_positions) == 2
        symbols = [p.symbol for p in all_positions]
        assert "000001.SZ" in symbols
        assert "000003.SZ" in symbols

    def test_list_all_empty(self, repo):
        """空持仓列表"""
        assert repo.list_all() == []


# ══════════════════════════════════════════════════════════════════════════════
# 事务兼容的 InMemory 仓储（接受可选 conn 参数）
# ══════════════════════════════════════════════════════════════════════════════


class TransactionalOrderRepository(InMemoryOrderRepository):
    """支持事务参数的订单仓储（fill_order 时 conn 被传递）"""

    def save(self, order, conn=None):
        return super().save(order)


class TransactionalPositionRepository(InMemoryPositionRepository):
    """支持事务参数的持仓仓储（fill_order 时 conn 被传递）"""

    def save(self, position, conn=None):
        return super().save(position)

    def get_by_symbol(self, symbol, conn=None):
        return super().get_by_symbol(symbol)


# ══════════════════════════════════════════════════════════════════════════════
# TradingService 领域服务测试
# ══════════════════════════════════════════════════════════════════════════════


class TestTradingService:
    """TradingService 领域服务测试"""

    @pytest.fixture
    def order_repo(self):
        return TransactionalOrderRepository()

    @pytest.fixture
    def position_repo(self):
        return TransactionalPositionRepository()

    @pytest.fixture
    def service(self, order_repo, position_repo):
        return TradingService(order_repo, position_repo)

    def test_create_order(self, service, order_repo):
        """创建订单"""
        order = service.create_order(
            symbol="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=10.5,
        )
        assert order.id is not None
        assert order.symbol == "000001.SZ"
        assert order.side == OrderSide.BUY
        assert order.order_type == OrderType.LIMIT
        assert order.quantity == 100
        assert order.price == 10.5
        assert order.status == OrderStatus.PENDING

    def test_create_order_saved_to_repo(self, service, order_repo):
        """创建的订单保存到仓储"""
        order = service.create_order(
            symbol="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=100,
        )
        retrieved = order_repo.get_by_id(order.id)
        assert retrieved is not None
        assert retrieved.symbol == "000001.SZ"

    def test_submit_order(self, service, order_repo):
        """提交订单"""
        order = service.create_order(
            symbol="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=10.5,
        )
        submitted = service.submit_order(order)
        assert submitted.status == OrderStatus.SUBMITTED

    def test_fill_order_buy(self, service, order_repo, position_repo):
        """买入成交：增加持仓"""
        order = service.create_order(
            symbol="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=10.5,
        )
        service.submit_order(order)
        filled = service.fill_order(order, 100, 10.5)

        assert filled.status == OrderStatus.FILLED
        assert filled.filled_quantity == 100

        # 验证持仓
        position = service.get_position("000001.SZ")
        assert position is not None
        assert position.quantity == 100
        assert position.avg_cost == 10.5

    def test_fill_order_partial_buy(self, service):
        """部分买入成交"""
        order = service.create_order(
            symbol="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=10.0,
        )
        service.submit_order(order)
        filled = service.fill_order(order, 30, 10.0)

        assert filled.status == OrderStatus.PARTIAL_FILLED
        assert filled.filled_quantity == 30

        position = service.get_position("000001.SZ")
        assert position.quantity == 30

    def test_fill_order_multiple_buys(self, service):
        """多次买入：平均成本计算"""
        order1 = service.create_order(
            symbol="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=10.0,
        )
        service.submit_order(order1)
        service.fill_order(order1, 100, 10.0)

        order2 = service.create_order(
            symbol="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=12.0,
        )
        service.submit_order(order2)
        service.fill_order(order2, 100, 12.0)

        position = service.get_position("000001.SZ")
        assert position.quantity == 200
        # 平均成本 = (100*10 + 100*12) / 200 = 11
        assert position.avg_cost == pytest.approx(11.0)

    def test_fill_order_sell(self, service):
        """卖出成交：减少持仓"""
        # 先买入建仓
        buy_order = service.create_order(
            symbol="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=10.0,
        )
        service.submit_order(buy_order)
        service.fill_order(buy_order, 100, 10.0)

        # 卖出
        sell_order = service.create_order(
            symbol="000001.SZ",
            side=OrderSide.SELL,
            order_type=OrderType.LIMIT,
            quantity=50,
            price=11.0,
        )
        service.submit_order(sell_order)
        filled = service.fill_order(sell_order, 50, 11.0)

        assert filled.status == OrderStatus.FILLED
        position = service.get_position("000001.SZ")
        assert position.quantity == 50

    def test_fill_order_sell_all(self, service):
        """全部卖出：持仓清零"""
        buy_order = service.create_order(
            symbol="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=10.0,
        )
        service.submit_order(buy_order)
        service.fill_order(buy_order, 100, 10.0)

        sell_order = service.create_order(
            symbol="000001.SZ",
            side=OrderSide.SELL,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=11.0,
        )
        service.submit_order(sell_order)
        service.fill_order(sell_order, 100, 11.0)

        position = service.get_position("000001.SZ")
        assert position.quantity == 0
        assert position.avg_cost == 0

    def test_cancel_order(self, service):
        """取消订单"""
        order = service.create_order(
            symbol="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=10.0,
        )
        service.submit_order(order)
        cancelled = service.cancel_order(order)
        assert cancelled.status == OrderStatus.CANCELLED

    def test_get_position_empty(self, service):
        """获取不存在的持仓"""
        assert service.get_position("999999.SZ") is None

    def test_get_all_positions(self, service):
        """获取所有持仓"""
        # 买入两个标的
        order1 = service.create_order(
            symbol="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=10.0,
        )
        service.submit_order(order1)
        service.fill_order(order1, 100, 10.0)

        order2 = service.create_order(
            symbol="000002.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=200,
            price=20.0,
        )
        service.submit_order(order2)
        service.fill_order(order2, 200, 20.0)

        positions = service.get_all_positions()
        assert len(positions) == 2

    def test_fill_order_rollback_on_error(self, service):
        """成交失败时回滚事务"""
        order = service.create_order(
            symbol="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=10.0,
        )
        service.submit_order(order)

        # Mock 持仓仓储在 save 时抛异常，模拟事务回滚
        def failing_position_save(position, conn=None):
            raise RuntimeError("模拟数据库错误")

        service._position_repo.save = failing_position_save

        # fill_order 应传播异常
        with pytest.raises(RuntimeError, match="模拟数据库错误"):
            service.fill_order(order, 100, 10.0)


class TestTransactionConnection:
    """_TransactionConnection 事务连接测试"""

    def test_memory_mode(self):
        """无 db_path 时为内存模式"""
        from backend.src.apps.trading.domain.services import _TransactionConnection

        conn = _TransactionConnection()
        # 不抛异常
        conn.execute("BEGIN")
        conn.commit()
        conn.rollback()

    def test_execute_commit(self):
        """execute + commit 不抛异常"""
        from backend.src.apps.trading.domain.services import _TransactionConnection

        conn = _TransactionConnection()
        conn.execute("BEGIN")
        conn.commit()

    def test_rollback(self):
        """rollback 不抛异常"""
        from backend.src.apps.trading.domain.services import _TransactionConnection

        conn = _TransactionConnection()
        conn.execute("BEGIN")
        conn.rollback()
