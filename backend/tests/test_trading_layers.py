"""Trading DDD 模块测试"""

import pytest

from backend.src.apps.trading.domain.entities import (
    Order,
    OrderSide,
    OrderStatus,
    Position,
)
from backend.src.apps.trading.domain.repositories import OrderRepository, PositionRepository
from backend.src.apps.trading.domain.value_objects import ExecutionConfig, PriceLevel, Quantity


# ===== Domain: Entities =====
class TestOrderEntity:
    def test_create_order_defaults(self):
        order = Order(symbol="000001", side=OrderSide.BUY, price=10.5, quantity=100)
        assert order.symbol == "000001"
        assert order.side == OrderSide.BUY
        assert order.price == 10.5
        assert order.quantity == 100
        assert order.status == OrderStatus.PENDING

    def test_order_submit(self):
        order = Order(symbol="000001")
        order.submit()
        assert order.status == OrderStatus.SUBMITTED

    def test_order_fill(self):
        order = Order(symbol="000001", quantity=100, price=10.0)
        order.fill(quantity=60, price=10.2)
        assert order.filled_quantity == 60
        assert order.status == OrderStatus.PARTIAL_FILLED
        order.fill(quantity=40, price=10.3)
        assert order.status == OrderStatus.FILLED

    def test_order_cancel(self):
        order = Order(symbol="000001")
        order.cancel()
        assert order.status == OrderStatus.CANCELLED

    def test_order_reject(self):
        order = Order(symbol="000001")
        order.reject("价格超出限制")
        assert order.status == OrderStatus.REJECTED

    def test_order_remaining_quantity(self):
        order = Order(symbol="000001", quantity=100)
        order.filled_quantity = 30
        assert order.remaining_quantity == 70

    def test_order_is_completed(self):
        order = Order(symbol="000001")
        assert not order.is_completed
        order.cancel()
        assert order.is_completed


class TestPositionEntity:
    def test_position_defaults(self):
        pos = Position(symbol="000001", quantity=100, avg_cost=10.0, current_price=10.5)
        assert pos.symbol == "000001"
        assert pos.quantity == 100

    def test_position_market_value(self):
        pos = Position(symbol="000001", quantity=100, avg_cost=10.0, current_price=10.5)
        assert pos.market_value == 1050.0

    def test_position_cost(self):
        pos = Position(symbol="000001", quantity=100, avg_cost=10.0)
        assert pos.cost == 1000.0

    def test_position_unrealized_pnl(self):
        pos = Position(symbol="000001", quantity=100, avg_cost=10.0, current_price=10.5)
        assert pos.unrealized_pnl == 50.0

    def test_position_unrealized_pnl_rate(self):
        pos = Position(symbol="000001", quantity=100, avg_cost=10.0, current_price=11.0)
        assert abs(pos.unrealized_pnl_rate - 0.1) < 1e-9

    def test_position_unrealized_pnl_rate_zero_cost(self):
        pos = Position(symbol="000001", quantity=100, avg_cost=0.0)
        assert pos.unrealized_pnl_rate == 0.0


# ===== Domain: Value Objects =====
class TestPriceLevel:
    def test_create_price_level(self):
        p = PriceLevel.from_float(10.5)
        assert p.to_float() == 10.5

    def test_price_level_zero_invalid(self):
        with pytest.raises(ValueError):
            PriceLevel(0)

    def test_price_level_negative_invalid(self):
        with pytest.raises(ValueError):
            PriceLevel(-1.0)

    def test_price_level_equality(self):
        p1 = PriceLevel.from_float(10.0)
        p2 = PriceLevel.from_float(10.0)
        assert p1 == p2

    def test_price_level_comparison(self):
        p1 = PriceLevel.from_float(10.0)
        p2 = PriceLevel.from_float(12.0)
        assert p1 < p2
        assert p2 > p1

    def test_price_level_add(self):
        p1 = PriceLevel.from_float(10.0)
        p2 = PriceLevel.from_float(2.5)
        result = p1 + p2
        assert result.to_float() == 12.5

    def test_price_level_str(self):
        p = PriceLevel.from_float(10.5)
        assert "10.50" in str(p)


class TestQuantity:
    def test_create_quantity(self):
        q = Quantity.from_int(100)
        assert q.to_int() == 100

    def test_quantity_zero_invalid(self):
        with pytest.raises(ValueError):
            Quantity(0)

    def test_quantity_negative_invalid(self):
        with pytest.raises(ValueError):
            Quantity(-10)

    def test_quantity_equality(self):
        assert Quantity.from_int(100) == Quantity.from_int(100)

    def test_quantity_comparison(self):
        assert Quantity.from_int(50) < Quantity.from_int(100)


class TestExecutionConfig:
    def test_default_config(self):
        config = ExecutionConfig()
        assert config.slippage == 0.001
        assert config.commission_rate == 0.0003

    def test_invalid_slippage(self):
        with pytest.raises(ValueError):
            ExecutionConfig(slippage=1.5)

    def test_invalid_commission_rate(self):
        with pytest.raises(ValueError):
            ExecutionConfig(commission_rate=-0.1)

    def test_effective_commission(self):
        config = ExecutionConfig(commission_rate=0.001, min_commission=5.0)
        # amount=10000, commission=10, > min_commission
        assert config.effective_commission(10000.0) == 10.0

    def test_effective_commission_min(self):
        config = ExecutionConfig(commission_rate=0.001, min_commission=5.0)
        # amount=1000, commission=1, < min_commission
        assert config.effective_commission(1000.0) == 5.0

    def test_apply_slippage_buy(self):
        config = ExecutionConfig(slippage=0.01)
        price = config.apply_slippage(10.0, "BUY")
        assert price == 10.1  # 10 * (1 + 0.01)

    def test_apply_slippage_sell(self):
        config = ExecutionConfig(slippage=0.01)
        price = config.apply_slippage(10.0, "SELL")
        assert price == 9.9  # 10 * (1 - 0.01)


# ===== Domain: Repository Interfaces =====
class TestOrderRepositoryInterface:
    def test_interface_has_required_methods(self):
        assert hasattr(OrderRepository, "save")
        assert hasattr(OrderRepository, "get_by_id")
        assert hasattr(OrderRepository, "list_by_symbol")
        assert hasattr(OrderRepository, "list_active")


class TestPositionRepositoryInterface:
    def test_interface_has_required_methods(self):
        assert hasattr(PositionRepository, "save")
        assert hasattr(PositionRepository, "get_by_symbol")
        assert hasattr(PositionRepository, "list_all")
