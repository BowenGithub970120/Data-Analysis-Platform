"""交易上下文 - API 控制器测试

由于TradingController使用函数式get_repos()而非FastAPI依赖注入，
这些测试主要验证schemas和基本路由行为。
"""

from datetime import datetime

import pytest

from backend.src.apps.trading.api.controllers import get_repos, router
from backend.src.apps.trading.api.schemas import OrderCreate, OrderResponse, PositionResponse
from backend.src.apps.trading.infrastructure.repositories import InMemoryOrderRepository, InMemoryPositionRepository


class TestTradingControllers:
    """交易控制器测试"""

    def test_get_repos_returns_instances(self):
        """测试 get_repos 函数返回正确的实例"""
        order_repo, position_repo = get_repos()
        assert isinstance(order_repo, InMemoryOrderRepository)
        assert isinstance(position_repo, InMemoryPositionRepository)

    def test_create_order_schema_validation_missing_symbol(self):
        """测试 OrderCreate schema 验证 - 缺少symbol"""
        from fastapi import FastAPI
        from pydantic import ValidationError

        app = FastAPI()
        app.include_router(router)

        # 直接测试schema
        with pytest.raises(ValidationError):
            OrderCreate(
                side="buy",
                quantity=100,
            )

    def test_create_order_schema_validation_missing_side(self):
        """测试 OrderCreate schema 验证 - 缺少side"""
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            OrderCreate(
                symbol="000001.SZ",
                quantity=100,
            )

    def test_create_order_schema_validation_missing_quantity(self):
        """测试 OrderCreate schema 验证 - 缺少quantity"""
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            OrderCreate(
                symbol="000001.SZ",
                side="buy",
            )

    def test_create_order_schema_with_all_fields(self):
        """测试 OrderCreate schema 所有字段"""
        order = OrderCreate(
            symbol="000001.SZ",
            side="buy",
            order_type="limit",
            quantity=100,
            price=10.5,
        )

        assert order.symbol == "000001.SZ"
        assert order.side == "buy"
        assert order.order_type == "limit"
        assert order.quantity == 100
        assert order.price == 10.5

    def test_create_order_schema_defaults(self):
        """测试 OrderCreate schema 默认值"""
        order = OrderCreate(
            symbol="000001.SZ",
            side="buy",
            quantity=100,
        )

        assert order.order_type == "market"  # 默认
        assert order.price == 0.0  # 默认

    def test_order_response_schema(self):
        """测试 OrderResponse schema"""
        response = OrderResponse(
            id=1,
            symbol="000001.SZ",
            side="buy",
            order_type="market",
            price=10.0,
            quantity=100,
            filled_quantity=0,
            remaining_quantity=100,
            status="pending",
            is_completed=False,
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )

        data = response.model_dump()
        assert data["id"] == 1
        assert data["symbol"] == "000001.SZ"
        assert data["status"] == "pending"

    def test_position_response_schema(self):
        """测试 PositionResponse schema"""
        response = PositionResponse(
            symbol="000001.SZ",
            quantity=1000,
            avg_cost=10.0,
            current_price=11.0,
            market_value=11000.0,
            unrealized_pnl=1000.0,
            unrealized_pnl_rate=0.1,
        )

        data = response.model_dump()
        assert data["symbol"] == "000001.SZ"
        assert data["quantity"] == 1000
        assert abs(data["unrealized_pnl_rate"] - 0.1) < 0.001

    def test_router_prefix(self):
        """测试路由器前缀"""
        assert router.prefix == "/api/v1/trading"

    def test_router_tags(self):
        """测试路由器标签"""
        assert router.tags == ["交易"]


class TestTradingSchemasValidation:
    """交易Schema验证测试"""

    @pytest.mark.parametrize("side", ["buy", "sell"])
    def test_order_side_valid(self, side):
        """测试订单方向有效值"""
        order = OrderCreate(
            symbol="000001.SZ",
            side=side,
            quantity=100,
        )
        assert order.side == side

    @pytest.mark.parametrize("order_type", ["market", "limit", "stop"])
    def test_order_type_valid(self, order_type):
        """测试订单类型有效值"""
        order = OrderCreate(
            symbol="000001.SZ",
            side="buy",
            order_type=order_type,
            quantity=100,
        )
        assert order.order_type == order_type

    def test_order_quantity_positive(self):
        """测试订单数量必须为正数 - 负数应触发验证错误"""
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            OrderCreate(
                symbol="000001.SZ",
                side="buy",
                quantity=-100,  # gt=0 约束应拦截负数
            )

    def test_order_price_non_negative(self):
        """测试订单价格必须为非负数 - 负数应触发验证错误"""
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            OrderCreate(
                symbol="000001.SZ",
                side="buy",
                quantity=100,
                price=-10.0,  # ge=0 约束应拦截负数
            )
