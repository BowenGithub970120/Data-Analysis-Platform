"""交易模块 - 应用层测试

覆盖 backend/src/apps/trading/application/ 下的：
- commands.py (CreateOrderCommand, SubmitOrderCommand, CancelOrderCommand)
- queries.py (GetOrderQuery, ListOrdersQuery, GetPositionQuery, ListPositionsQuery)
- command_handlers.py (TradingCommandHandler)
- query_handlers.py (TradingQueryHandler)
"""

from unittest.mock import MagicMock

import pytest

from backend.src.apps.trading.application.command_handlers import TradingCommandHandler
from backend.src.apps.trading.application.commands import (
    CancelOrderCommand,
    CreateOrderCommand,
    SubmitOrderCommand,
)
from backend.src.apps.trading.application.queries import (
    GetOrderQuery,
    GetPositionQuery,
    ListOrdersQuery,
    ListPositionsQuery,
)
from backend.src.apps.trading.application.query_handlers import TradingQueryHandler
from backend.src.apps.trading.domain.entities import (
    Order,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
)
from backend.src.apps.trading.infrastructure.repositories import (
    InMemoryOrderRepository,
    InMemoryPositionRepository,
)


# ══════════════════════════════════════════════════════════════════════════════
# 事务兼容的 InMemory 仓储（接受可选 conn 参数，fill_order 时被传递）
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
# 命令对象测试
# ══════════════════════════════════════════════════════════════════════════════


class TestCreateOrderCommand:
    """CreateOrderCommand 命令对象测试"""

    def test_construction(self):
        """构造"""
        cmd = CreateOrderCommand(
            symbol="000001.SZ",
            side="buy",
            order_type="limit",
            quantity=100,
            price=10.5,
        )
        assert cmd.symbol == "000001.SZ"
        assert cmd.side == "buy"
        assert cmd.order_type == "limit"
        assert cmd.quantity == 100
        assert cmd.price == 10.5

    def test_default_price(self):
        """默认价格为 0"""
        cmd = CreateOrderCommand(
            symbol="000001.SZ",
            side="buy",
            order_type="market",
            quantity=100,
        )
        assert cmd.price == 0.0


class TestSubmitOrderCommand:
    """SubmitOrderCommand 命令对象测试"""

    def test_construction(self):
        """构造"""
        cmd = SubmitOrderCommand(order_id=1)
        assert cmd.order_id == 1


class TestCancelOrderCommand:
    """CancelOrderCommand 命令对象测试"""

    def test_construction(self):
        """构造"""
        cmd = CancelOrderCommand(order_id=1)
        assert cmd.order_id == 1


# ══════════════════════════════════════════════════════════════════════════════
# 查询对象测试
# ══════════════════════════════════════════════════════════════════════════════


class TestGetOrderQuery:
    """GetOrderQuery 查询对象测试"""

    def test_construction(self):
        """构造"""
        query = GetOrderQuery(order_id=1)
        assert query.order_id == 1


class TestListOrdersQuery:
    """ListOrdersQuery 查询对象测试"""

    def test_default_values(self):
        """默认值为 None"""
        query = ListOrdersQuery()
        assert query.symbol is None
        assert query.status is None

    def test_with_symbol(self):
        """带标的查询"""
        query = ListOrdersQuery(symbol="000001.SZ")
        assert query.symbol == "000001.SZ"
        assert query.status is None

    def test_with_status(self):
        """带状态查询"""
        query = ListOrdersQuery(status="filled")
        assert query.symbol is None
        assert query.status == "filled"

    def test_with_both(self):
        """同时带标的和状态"""
        query = ListOrdersQuery(symbol="000001.SZ", status="pending")
        assert query.symbol == "000001.SZ"
        assert query.status == "pending"


class TestGetPositionQuery:
    """GetPositionQuery 查询对象测试"""

    def test_construction(self):
        """构造"""
        query = GetPositionQuery(symbol="000001.SZ")
        assert query.symbol == "000001.SZ"


class TestListPositionsQuery:
    """ListPositionsQuery 查询对象测试"""

    def test_construction(self):
        """构造（无参数）"""
        query = ListPositionsQuery()
        assert isinstance(query, ListPositionsQuery)


# ══════════════════════════════════════════════════════════════════════════════
# TradingCommandHandler 测试
# ══════════════════════════════════════════════════════════════════════════════


class TestTradingCommandHandler:
    """TradingCommandHandler 命令处理器测试"""

    @pytest.fixture
    def order_repo(self):
        return InMemoryOrderRepository()

    @pytest.fixture
    def position_repo(self):
        return InMemoryPositionRepository()

    @pytest.fixture
    def handler(self, order_repo, position_repo):
        return TradingCommandHandler(order_repo, position_repo)

    def test_handle_create_order(self, handler):
        """处理创建订单命令"""
        cmd = CreateOrderCommand(
            symbol="000001.SZ",
            side="buy",
            order_type="limit",
            quantity=100,
            price=10.5,
        )
        order = handler.handle_create_order(cmd)
        assert order.id is not None
        assert order.symbol == "000001.SZ"
        assert order.side == OrderSide.BUY
        assert order.order_type == OrderType.LIMIT
        assert order.quantity == 100
        assert order.price == 10.5
        assert order.status == OrderStatus.PENDING

    def test_handle_create_order_market(self, handler):
        """创建市价单"""
        cmd = CreateOrderCommand(
            symbol="000002.SZ",
            side="sell",
            order_type="market",
            quantity=200,
        )
        order = handler.handle_create_order(cmd)
        assert order.side == OrderSide.SELL
        assert order.order_type == OrderType.MARKET
        assert order.price == 0.0

    def test_handle_submit_order_success(self, handler):
        """处理提交订单命令：成功"""
        # 先创建订单
        create_cmd = CreateOrderCommand(
            symbol="000001.SZ",
            side="buy",
            order_type="limit",
            quantity=100,
            price=10.5,
        )
        order = handler.handle_create_order(create_cmd)

        # 提交订单
        submit_cmd = SubmitOrderCommand(order_id=order.id)
        submitted = handler.handle_submit_order(submit_cmd)
        assert submitted is not None
        assert submitted.status == OrderStatus.SUBMITTED

    def test_handle_submit_order_not_found(self, handler):
        """处理提交订单命令：订单不存在"""
        submit_cmd = SubmitOrderCommand(order_id=999)
        result = handler.handle_submit_order(submit_cmd)
        assert result is None

    def test_handle_cancel_order_success(self, handler):
        """处理取消订单命令：成功"""
        create_cmd = CreateOrderCommand(
            symbol="000001.SZ",
            side="buy",
            order_type="limit",
            quantity=100,
            price=10.5,
        )
        order = handler.handle_create_order(create_cmd)

        cancel_cmd = CancelOrderCommand(order_id=order.id)
        cancelled = handler.handle_cancel_order(cancel_cmd)
        assert cancelled is not None
        assert cancelled.status == OrderStatus.CANCELLED

    def test_handle_cancel_order_not_found(self, handler):
        """处理取消订单命令：订单不存在"""
        cancel_cmd = CancelOrderCommand(order_id=999)
        result = handler.handle_cancel_order(cancel_cmd)
        assert result is None

    def test_handle_create_order_with_invalid_side(self, handler):
        """无效的 side 值抛异常"""
        cmd = CreateOrderCommand(
            symbol="000001.SZ",
            side="invalid",
            order_type="limit",
            quantity=100,
            price=10.5,
        )
        with pytest.raises(ValueError):
            handler.handle_create_order(cmd)

    def test_handle_create_order_with_invalid_type(self, handler):
        """无效的 order_type 值抛异常"""
        cmd = CreateOrderCommand(
            symbol="000001.SZ",
            side="buy",
            order_type="invalid",
            quantity=100,
            price=10.5,
        )
        with pytest.raises(ValueError):
            handler.handle_create_order(cmd)


# ══════════════════════════════════════════════════════════════════════════════
# TradingQueryHandler 测试
# ══════════════════════════════════════════════════════════════════════════════


class TestTradingQueryHandler:
    """TradingQueryHandler 查询处理器测试"""

    @pytest.fixture
    def order_repo(self):
        return TransactionalOrderRepository()

    @pytest.fixture
    def position_repo(self):
        return TransactionalPositionRepository()

    @pytest.fixture
    def handler(self, order_repo, position_repo):
        return TradingQueryHandler(order_repo, position_repo)

    def test_handle_get_order_exists(self, handler, order_repo):
        """处理获取订单查询：存在"""
        order = Order(symbol="000001.SZ", quantity=100, status=OrderStatus.PENDING)
        order_repo.save(order)

        query = GetOrderQuery(order_id=order.id)
        result = handler.handle_get_order(query)
        assert result is not None
        assert result.symbol == "000001.SZ"

    def test_handle_get_order_not_exists(self, handler):
        """处理获取订单查询：不存在"""
        query = GetOrderQuery(order_id=999)
        result = handler.handle_get_order(query)
        assert result is None

    def test_handle_list_orders_by_symbol(self, handler, order_repo):
        """处理获取订单列表查询：按标的"""
        order1 = Order(symbol="000001.SZ", quantity=100, status=OrderStatus.SUBMITTED)
        order2 = Order(symbol="000002.SZ", quantity=200, status=OrderStatus.SUBMITTED)
        order3 = Order(symbol="000001.SZ", quantity=50, status=OrderStatus.FILLED)
        order_repo.save(order1)
        order_repo.save(order2)
        order_repo.save(order3)

        query = ListOrdersQuery(symbol="000001.SZ")
        result = handler.handle_list_orders(query)
        assert len(result) == 2

    def test_handle_list_orders_by_symbol_and_status(self, handler, order_repo):
        """处理获取订单列表查询：按标的+状态"""
        order1 = Order(symbol="000001.SZ", quantity=100, status=OrderStatus.SUBMITTED)
        order2 = Order(symbol="000001.SZ", quantity=200, status=OrderStatus.FILLED)
        order_repo.save(order1)
        order_repo.save(order2)

        query = ListOrdersQuery(symbol="000001.SZ", status="submitted")
        result = handler.handle_list_orders(query)
        assert len(result) == 1
        assert result[0].status == OrderStatus.SUBMITTED

    def test_handle_list_orders_no_symbol(self, handler, order_repo):
        """处理获取订单列表查询：无标的（返回活跃订单）"""
        order1 = Order(symbol="000001.SZ", quantity=100, status=OrderStatus.SUBMITTED)
        order2 = Order(symbol="000002.SZ", quantity=200, status=OrderStatus.FILLED)
        order3 = Order(symbol="000003.SZ", quantity=50, status=OrderStatus.PENDING)
        order_repo.save(order1)
        order_repo.save(order2)
        order_repo.save(order3)

        query = ListOrdersQuery()
        result = handler.handle_list_orders(query)
        # 活跃订单 = SUBMITTED + PENDING = 2
        assert len(result) == 2

    def test_handle_get_position_exists(self, handler, order_repo, position_repo):
        """处理获取持仓查询：存在"""
        # 先通过命令处理器创建并成交订单
        from backend.src.apps.trading.domain.services import TradingService

        service = TradingService(order_repo, position_repo)
        order = service.create_order(
            symbol="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.LIMIT,
            quantity=100,
            price=10.0,
        )
        service.submit_order(order)
        service.fill_order(order, 100, 10.0)

        query = GetPositionQuery(symbol="000001.SZ")
        result = handler.handle_get_position(query)
        assert result is not None
        assert result.symbol == "000001.SZ"
        assert result.quantity == 100

    def test_handle_get_position_not_exists(self, handler):
        """处理获取持仓查询：不存在"""
        query = GetPositionQuery(symbol="999999.SZ")
        result = handler.handle_get_position(query)
        assert result is None

    def test_handle_list_positions_empty(self, handler):
        """处理获取持仓列表查询：空"""
        query = ListPositionsQuery()
        result = handler.handle_list_positions(query)
        assert result == []

    def test_handle_list_positions_with_data(self, handler, order_repo, position_repo):
        """处理获取持仓列表查询：有数据"""
        from backend.src.apps.trading.domain.services import TradingService

        service = TradingService(order_repo, position_repo)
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

        query = ListPositionsQuery()
        result = handler.handle_list_positions(query)
        assert len(result) == 2


# ══════════════════════════════════════════════════════════════════════════════
# Mock 仓储测试
# ══════════════════════════════════════════════════════════════════════════════


class TestTradingCommandHandlerWithMock:
    """使用 Mock 仓储测试 TradingCommandHandler"""

    @pytest.fixture
    def mock_order_repo(self):
        repo = MagicMock()
        repo.save = MagicMock(side_effect=lambda o: o)
        return repo

    @pytest.fixture
    def mock_position_repo(self):
        return MagicMock()

    @pytest.fixture
    def handler(self, mock_order_repo, mock_position_repo):
        return TradingCommandHandler(mock_order_repo, mock_position_repo)

    def test_create_order_calls_repo_save(self, handler, mock_order_repo):
        """创建订单调用仓储 save"""
        cmd = CreateOrderCommand(
            symbol="000001.SZ",
            side="buy",
            order_type="limit",
            quantity=100,
            price=10.5,
        )
        handler.handle_create_order(cmd)
        mock_order_repo.save.assert_called_once()

    def test_submit_order_calls_repo_get_and_save(self, handler, mock_order_repo):
        """提交订单调用仓储 get_by_id 和 save"""
        order = Order(id=1, symbol="000001.SZ", quantity=100, status=OrderStatus.PENDING)
        mock_order_repo.get_by_id = MagicMock(return_value=order)

        cmd = SubmitOrderCommand(order_id=1)
        handler.handle_submit_order(cmd)

        mock_order_repo.get_by_id.assert_called_once_with(1)
        mock_order_repo.save.assert_called()

    def test_cancel_order_calls_repo_get_and_save(self, handler, mock_order_repo):
        """取消订单调用仓储 get_by_id 和 save"""
        order = Order(id=1, symbol="000001.SZ", quantity=100, status=OrderStatus.SUBMITTED)
        mock_order_repo.get_by_id = MagicMock(return_value=order)

        cmd = CancelOrderCommand(order_id=1)
        handler.handle_cancel_order(cmd)

        mock_order_repo.get_by_id.assert_called_once_with(1)
        mock_order_repo.save.assert_called()


class TestTradingQueryHandlerWithMock:
    """使用 Mock 仓储测试 TradingQueryHandler"""

    @pytest.fixture
    def mock_order_repo(self):
        return MagicMock()

    @pytest.fixture
    def mock_position_repo(self):
        return MagicMock()

    @pytest.fixture
    def handler(self, mock_order_repo, mock_position_repo):
        return TradingQueryHandler(mock_order_repo, mock_position_repo)

    def test_get_order_calls_repo(self, handler, mock_order_repo):
        """获取订单调用仓储 get_by_id"""
        order = Order(id=1, symbol="000001.SZ", quantity=100)
        mock_order_repo.get_by_id = MagicMock(return_value=order)

        query = GetOrderQuery(order_id=1)
        result = handler.handle_get_order(query)

        mock_order_repo.get_by_id.assert_called_once_with(1)
        assert result == order

    def test_list_orders_by_symbol_calls_repo(self, handler, mock_order_repo):
        """按标的查询订单调用仓储 list_by_symbol"""
        orders = [Order(symbol="000001.SZ", quantity=100)]
        mock_order_repo.list_by_symbol = MagicMock(return_value=orders)

        query = ListOrdersQuery(symbol="000001.SZ", status="pending")
        result = handler.handle_list_orders(query)

        mock_order_repo.list_by_symbol.assert_called_once()
        assert result == orders

    def test_list_orders_no_symbol_calls_list_active(self, handler, mock_order_repo):
        """无标的查询订单调用仓储 list_active"""
        orders = [Order(symbol="000001.SZ", quantity=100)]
        mock_order_repo.list_active = MagicMock(return_value=orders)

        query = ListOrdersQuery()
        result = handler.handle_list_orders(query)

        mock_order_repo.list_active.assert_called_once()
        assert result == orders
