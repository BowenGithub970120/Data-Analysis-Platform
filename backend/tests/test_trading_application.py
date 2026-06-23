"""交易上下文 - Application层测试"""

from backend.src.apps.trading.application.commands import (
    CancelOrderCommand,
    CreateOrderCommand,
    SubmitOrderCommand,
)
from backend.src.apps.trading.domain.entities import Order, OrderSide, OrderStatus, OrderType
from backend.src.apps.trading.infrastructure.repositories import InMemoryOrderRepository, InMemoryPositionRepository


class TestTradingCommandHandlers:
    """TradingCommandHandler 测试"""

    def test_handle_create_order(self):
        """测试处理创建订单"""
        from backend.src.apps.trading.application.command_handlers import TradingCommandHandler

        order_repo = InMemoryOrderRepository()
        position_repo = InMemoryPositionRepository()
        handler = TradingCommandHandler(order_repo, position_repo)

        command = CreateOrderCommand(
            symbol="000001.SZ",
            side="buy",
            order_type="market",
            quantity=100,
            price=10.0,
        )

        order = handler.handle_create_order(command)

        assert order.symbol == "000001.SZ"
        assert order.side == OrderSide.BUY
        assert order.order_type == OrderType.MARKET
        assert order.quantity == 100
        assert order.price == 10.0
        assert order.status == OrderStatus.PENDING

    def test_handle_submit_order(self):
        """测试处理提交订单"""
        from backend.src.apps.trading.application.command_handlers import TradingCommandHandler

        order_repo = InMemoryOrderRepository()
        position_repo = InMemoryPositionRepository()
        handler = TradingCommandHandler(order_repo, position_repo)

        # 先创建订单
        order = Order(
            symbol="600000.SH",
            side=OrderSide.SELL,
            order_type=OrderType.LIMIT,
            quantity=50,
            price=8.5,
        )
        order_repo.save(order)

        command = SubmitOrderCommand(order_id=order.id)
        result = handler.handle_submit_order(command)

        assert result is not None
        assert result.status == OrderStatus.SUBMITTED

    def test_handle_submit_order_not_found(self):
        """测试处理提交不存在的订单"""
        from backend.src.apps.trading.application.command_handlers import TradingCommandHandler

        order_repo = InMemoryOrderRepository()
        position_repo = InMemoryPositionRepository()
        handler = TradingCommandHandler(order_repo, position_repo)

        command = SubmitOrderCommand(order_id=999)
        result = handler.handle_submit_order(command)

        assert result is None

    def test_handle_cancel_order(self):
        """测试处理取消订单"""
        from backend.src.apps.trading.application.command_handlers import TradingCommandHandler

        order_repo = InMemoryOrderRepository()
        position_repo = InMemoryPositionRepository()
        handler = TradingCommandHandler(order_repo, position_repo)

        # 先创建订单
        order = Order(
            symbol="000001.SZ",
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=100,
            price=10.0,
        )
        order_repo.save(order)

        command = CancelOrderCommand(order_id=order.id)
        result = handler.handle_cancel_order(command)

        assert result is not None
        assert result.status == OrderStatus.CANCELLED

    def test_handle_cancel_order_not_found(self):
        """测试处理取消不存在的订单"""
        from backend.src.apps.trading.application.command_handlers import TradingCommandHandler

        order_repo = InMemoryOrderRepository()
        position_repo = InMemoryPositionRepository()
        handler = TradingCommandHandler(order_repo, position_repo)

        command = CancelOrderCommand(order_id=999)
        result = handler.handle_cancel_order(command)

        assert result is None


class TestTradingQueryHandlers:
    """TradingQueryHandler 测试"""

    def test_handle_list_orders(self):
        """测试处理查询订单列表"""
        order_repo = InMemoryOrderRepository()
        position_repo = InMemoryPositionRepository()

        # 创建多个订单
        for i in range(3):
            order = Order(
                symbol=f"00000{i}.SZ",
                side=OrderSide.BUY,
                order_type=OrderType.MARKET,
                quantity=100 * (i + 1),
                price=10.0,
            )
            order_repo.save(order)

        from backend.src.apps.trading.application.queries import ListOrdersQuery
        from backend.src.apps.trading.application.query_handlers import TradingQueryHandler

        handler = TradingQueryHandler(order_repo, position_repo)
        query = ListOrdersQuery()
        results = handler.handle_list_orders(query)

        assert len(results) == 3

    def test_handle_list_orders_filter_by_symbol(self):
        """测试按股票代码过滤订单"""
        order_repo = InMemoryOrderRepository()
        position_repo = InMemoryPositionRepository()

        order_repo.save(
            Order(
                symbol="000001.SZ",
                side=OrderSide.BUY,
                order_type=OrderType.MARKET,
                quantity=100,
                price=10.0,
            )
        )
        order_repo.save(
            Order(
                symbol="600000.SH",
                side=OrderSide.BUY,
                order_type=OrderType.MARKET,
                quantity=200,
                price=8.0,
            )
        )

        from backend.src.apps.trading.application.queries import ListOrdersQuery
        from backend.src.apps.trading.application.query_handlers import TradingQueryHandler

        handler = TradingQueryHandler(order_repo, position_repo)
        query = ListOrdersQuery(symbol="000001.SZ")
        results = handler.handle_list_orders(query)

        assert len(results) == 1
        assert results[0].symbol == "000001.SZ"

    def test_handle_list_positions(self):
        """测试处理查询持仓列表"""
        order_repo = InMemoryOrderRepository()
        position_repo = InMemoryPositionRepository()

        from backend.src.apps.trading.application.queries import ListPositionsQuery
        from backend.src.apps.trading.application.query_handlers import TradingQueryHandler

        handler = TradingQueryHandler(order_repo, position_repo)
        query = ListPositionsQuery()
        results = handler.handle_list_positions(query)

        assert isinstance(results, list)


class TestTradingCommands:
    """Trading 命令测试"""

    def test_create_order_command_fields(self):
        """测试 CreateOrderCommand 字段"""
        command = CreateOrderCommand(
            symbol="000001.SZ",
            side="buy",
            order_type="limit",
            quantity=1000,
            price=15.5,
        )

        assert command.symbol == "000001.SZ"
        assert command.side == "buy"
        assert command.order_type == "limit"
        assert command.quantity == 1000
        assert command.price == 15.5

    def test_create_order_command_default_price(self):
        """测试 CreateOrderCommand 默认价格"""
        command = CreateOrderCommand(
            symbol="000001.SZ",
            side="buy",
            order_type="market",
            quantity=100,
        )
        assert command.price == 0.0

    def test_submit_order_command(self):
        """测试 SubmitOrderCommand"""
        command = SubmitOrderCommand(order_id=123)
        assert command.order_id == 123

    def test_cancel_order_command(self):
        """测试 CancelOrderCommand"""
        command = CancelOrderCommand(order_id=456)
        assert command.order_id == 456


class TestTradingQueries:
    """Trading 查询测试"""

    def test_list_orders_query(self):
        """测试 ListOrdersQuery"""
        from backend.src.apps.trading.application.queries import ListOrdersQuery

        query = ListOrdersQuery()
        assert query.symbol is None

        query_with_symbol = ListOrdersQuery(symbol="000001.SZ")
        assert query_with_symbol.symbol == "000001.SZ"

    def test_list_positions_query(self):
        """测试 ListPositionsQuery"""
        from backend.src.apps.trading.application.queries import ListPositionsQuery

        query = ListPositionsQuery()
        # ListPositionsQuery 不需要参数
        assert query is not None
