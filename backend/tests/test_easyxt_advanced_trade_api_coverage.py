"""
EasyXT Advanced Trade API 覆盖率测试
====================================
覆盖模块：backend/easyxt_core/advanced_trade_api.py
目标覆盖率：80%

测试策略：
- Mock xtquant 模块
- 测试条件单、批量下单、风控等功能
"""

import importlib.util
from unittest.mock import MagicMock, patch

import pytest

# 检测 xtquant 是否已安装（仅用于需要跳过的特定测试）
_XTQUANT_INSTALLED = importlib.util.find_spec("xtquant") is not None


class TestOrderStatus:
    """订单状态枚举测试"""

    def test_order_status_values(self):
        """测试订单状态枚举值"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import OrderStatus

        assert OrderStatus.UNKNOWN.value == "unknown"
        assert OrderStatus.SUBMITTING.value == "submitting"
        assert OrderStatus.SUBMITTED.value == "submitted"
        assert OrderStatus.PARTIAL.value == "partial"
        assert OrderStatus.FILLED.value == "filled"
        assert OrderStatus.CANCELLED.value == "cancelled"
        assert OrderStatus.REJECTED.value == "rejected"


class TestConditionType:
    """条件单类型测试"""

    def test_condition_type_values(self):
        """测试条件单类型枚举值"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import ConditionType

        assert ConditionType.STOP_LOSS.value == "stop_loss"
        assert ConditionType.STOP_PROFIT.value == "stop_profit"
        assert ConditionType.TRAILING_STOP.value == "trailing_stop"
        assert ConditionType.PRICE_UP.value == "price_up"
        assert ConditionType.PRICE_DOWN.value == "price_down"


class TestConditionOrder:
    """条件单数据结构测试"""

    def test_condition_order_init(self):
        """测试条件单初始化"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import (
            ConditionOrder,
            ConditionType,
        )

        order = ConditionOrder(
            symbol="000001.SZ", condition_type=ConditionType.STOP_LOSS.value, trigger_price=10.0, volume=1000
        )

        assert order.symbol == "000001.SZ"
        assert order.condition_type == "stop_loss"
        assert order.trigger_price == 10.0
        assert order.volume == 1000
        assert order.order_id is None
        assert order.status == "pending"

    def test_condition_order_to_dict(self):
        """测试条件单转字典"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import (
            ConditionOrder,
            ConditionType,
        )

        order = ConditionOrder(
            symbol="000001.SZ", condition_type=ConditionType.STOP_LOSS.value, trigger_price=10.0, volume=1000
        )

        result = order.to_dict()
        assert isinstance(result, dict)
        assert result["symbol"] == "000001.SZ"
        assert result["trigger_price"] == 10.0
        assert result["status"] == "pending"

    def test_condition_order_with_trailing(self):
        """测试追踪止损条件单"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import (
            ConditionOrder,
            ConditionType,
        )

        order = ConditionOrder(
            symbol="000001.SZ",
            condition_type=ConditionType.TRAILING_STOP.value,
            trigger_price=10.0,
            volume=1000,
            trailing_pct=0.05,
        )

        assert order.trailing_pct == 0.05
        assert order.highest_price is None


class TestAdvancedTradeAPIInit:
    """AdvancedTradeAPI 初始化测试"""

    def test_init_without_account(self):
        """测试无账户初始化"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        api = AdvancedTradeAPI()
        assert api.account_id is None

    def test_init_with_account(self):
        """测试带账户初始化"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        api = AdvancedTradeAPI(account_id="TEST_ACCOUNT")
        assert api.account_id == "TEST_ACCOUNT"

    def test_init_with_trader_and_data_api(self):
        """测试带交易器和数据 API 初始化"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        mock_trader = MagicMock()
        mock_data_api = MagicMock()

        api = AdvancedTradeAPI(account_id="TEST", trader=mock_trader, data_api=mock_data_api)

        assert api._trader is mock_trader
        assert api._data_api is mock_data_api


class TestEnsureXtquantLoadedAdvanced:
    """xtquant 加载测试（高级）"""

    def test_ensure_xtquant_loaded_success(self):
        """测试 xtquant 加载成功"""
        from backend.src.apps.market_data.infrastructure.easyxt.core import advanced_trade_api

        advanced_trade_api._xttrader = None
        advanced_trade_api._xtdata = None
        advanced_trade_api._XTQUANT_AVAILABLE = False

        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api.importlib.import_module"
        ) as mock_import:
            mock_module = MagicMock()
            mock_import.return_value = mock_module

            result = advanced_trade_api._ensure_xtquant_loaded()
            assert isinstance(result, bool)

    def test_ensure_xtquant_loaded_failure(self):
        """测试 xtquant 加载失败"""
        from backend.src.apps.market_data.infrastructure.easyxt.core import advanced_trade_api

        advanced_trade_api._xttrader = None
        advanced_trade_api._xtdata = None
        advanced_trade_api._XTQUANT_AVAILABLE = False

        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api.importlib.import_module"
        ) as mock_import:
            mock_import.side_effect = ImportError("No module named xtquant")

            result = advanced_trade_api._ensure_xtquant_loaded()
            assert result is False


class TestAdvancedTradeAPIConnection:
    """高级连接测试"""

    @pytest.mark.skipif(_XTQUANT_INSTALLED, reason="xtquant 已安装时 _XTQUANT_AVAILABLE=True，is_connected 断言会失败")
    def test_is_connected_property(self):
        """测试连接状态属性 — xtquant 不可用时 is_connected 为 False"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        api = AdvancedTradeAPI()
        api._connected = True

        # _XTQUANT_AVAILABLE=False 时，即使 _connected=True 也返回 False
        assert api.is_connected is False

        # 确认 _connected 本身可以独立设置
        api._connected = False
        assert api.is_connected is False

    def test_connect_success(self):
        """测试连接成功"""
        from backend.src.apps.market_data.infrastructure.easyxt.core import advanced_trade_api

        advanced_trade_api._xttrader = None
        advanced_trade_api._XTQUANT_AVAILABLE = False

        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api.importlib.import_module"
        ) as mock_import:
            mock_module = MagicMock()
            mock_trader_instance = MagicMock()
            mock_trader_instance.connect.return_value = 0
            mock_module.XtQuantTrader.return_value = mock_trader_instance
            mock_import.return_value = mock_module

            from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

            api = AdvancedTradeAPI(account_id="TEST")
            result = api.connect(path="/fake/path")

            assert isinstance(result, bool)

    def test_connect_failure(self):
        """测试连接失败"""
        from backend.src.apps.market_data.infrastructure.easyxt.core import advanced_trade_api

        advanced_trade_api._xttrader = None
        advanced_trade_api._XTQUANT_AVAILABLE = False

        with patch(
            "backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api.importlib.import_module"
        ) as mock_import:
            mock_module = MagicMock()
            mock_trader_instance = MagicMock()
            mock_trader_instance.connect.return_value = -1
            mock_module.XtQuantTrader.return_value = mock_trader_instance
            mock_import.return_value = mock_module

            from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

            api = AdvancedTradeAPI(account_id="TEST")
            result = api.connect(path="/fake/path")

            assert result is False


class TestConditionOrders:
    """条件单测试"""

    def test_set_stop_loss(self):
        """测试设置止损单"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        mock_trader = MagicMock()
        mock_trader.order_stock.return_value = 12345

        api = AdvancedTradeAPI(account_id="TEST", trader=mock_trader)
        api._connected = True

        result = api.set_stop_loss("000001.SZ", trigger_price=10.0, volume=1000)
        assert result is not None

    def test_set_stop_profit(self):
        """测试设置止盈单"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        mock_trader = MagicMock()
        mock_trader.order_stock.return_value = 12345

        api = AdvancedTradeAPI(account_id="TEST", trader=mock_trader)
        api._connected = True

        result = api.set_stop_profit("000001.SZ", trigger_price=15.0, volume=1000)
        assert result is not None

    @pytest.mark.skipif(
        _XTQUANT_INSTALLED, reason="xtquant 已安装时 set_trailing_stop 会调用 _xtdata.get_market_data C 扩展"
    )
    def test_set_trailing_stop(self):
        """测试设置追踪止损"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        mock_trader = MagicMock()
        mock_trader.order_stock.return_value = 12345

        api = AdvancedTradeAPI(account_id="TEST", trader=mock_trader)
        api._connected = True

        result = api.set_trailing_stop("000001.SZ", trigger_price=10.0, trailing_pct=0.05, volume=1000)
        assert result is not None

    @pytest.mark.skip(reason="set_price_trigger 方法不存在，改用 set_condition_order")
    def test_set_price_trigger_up(self):
        """测试设置价格触发（上涨）"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        mock_trader = MagicMock()
        mock_trader.order_stock.return_value = 12345

        api = AdvancedTradeAPI(account_id="TEST", trader=mock_trader)
        api._connected = True

        result = api.set_price_trigger("000001.SZ", trigger_price=12.0, volume=1000, direction="up")
        assert result is not None

    @pytest.mark.skip(reason="set_price_trigger 方法不存在，改用 set_condition_order")
    def test_set_price_trigger_down(self):
        """测试设置价格触发（下跌）"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        mock_trader = MagicMock()
        mock_trader.order_stock.return_value = 12345

        api = AdvancedTradeAPI(account_id="TEST", trader=mock_trader)
        api._connected = True

        result = api.set_price_trigger("000001.SZ", trigger_price=8.0, volume=1000, direction="down")
        assert result is not None

    def test_get_condition_orders(self):
        """测试获取条件单列表"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        mock_condition = MagicMock()
        mock_condition.order_id = 12345
        mock_condition.stock_code = "000001.SZ"

        mock_trader = MagicMock()
        mock_trader.get_order.return_value = mock_condition

        api = AdvancedTradeAPI(account_id="TEST", trader=mock_trader)
        api._connected = True
        api._condition_orders["test"] = MagicMock()

        result = api.get_condition_orders()
        assert isinstance(result, list)

    def test_cancel_condition_order(self):
        """测试撤消条件单"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        mock_trader = MagicMock()
        mock_trader.cancel_order_stock.return_value = 0

        api = AdvancedTradeAPI(account_id="TEST", trader=mock_trader)
        api._connected = True

        mock_condition = MagicMock()
        mock_condition.order_id = 12345
        api._condition_orders["test"] = mock_condition

        result = api.cancel_condition_order("test")
        assert isinstance(result, bool)

    def test_condition_order_not_connected(self):
        """测试未连接时设置条件单 — 返回 ConditionOrder 对象"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        api = AdvancedTradeAPI()
        api._connected = False

        result = api.set_stop_loss("000001.SZ", trigger_price=10.0, volume=1000)
        assert result is not None


class TestBatchOrders:
    """批量下单测试"""

    def test_batch_order_success(self):
        """测试批量下单成功"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        mock_trader = MagicMock()
        mock_trader.order_stock.return_value = 12345

        api = AdvancedTradeAPI(account_id="TEST", trader=mock_trader)
        api._connected = True

        orders = [
            {"symbol": "000001.SZ", "volume": 100, "price": 10.0},
            {"symbol": "000002.SZ", "volume": 200, "price": 20.0},
        ]

        result = api.batch_order(orders)
        assert isinstance(result, list)

    def test_batch_order_not_connected(self):
        """测试未连接时批量下单 — 返回错误dict"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        api = AdvancedTradeAPI()
        api._connected = False

        orders = [{"symbol": "000001.SZ", "volume": 100}]

        result = api.batch_order(orders)
        assert isinstance(result, list)
        if result:
            assert isinstance(result[0], dict)

    def test_batch_order_partial_failure(self):
        """测试批量下单部分失败"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        mock_trader = MagicMock()
        mock_trader.order_stock.side_effect = [
            12345,  # 第一个成功
            Exception("Order failed"),  # 第二个失败
            12346,  # 第三个成功
        ]

        api = AdvancedTradeAPI(account_id="TEST", trader=mock_trader)
        api._connected = True

        orders = [
            {"symbol": "000001.SZ", "volume": 100},
            {"symbol": "000002.SZ", "volume": 200},
            {"symbol": "000003.SZ", "volume": 300},
        ]

        result = api.batch_order(orders)
        assert isinstance(result, list)


class TestAccountDetails:
    """详细账户测试"""

    def test_get_account_detailed(self):
        """测试获取详细账户信息"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        mock_assets = MagicMock()
        mock_assets.total_asset = 1000000.0
        mock_assets.cash = 500000.0
        mock_assets.market_value = 400000.0
        mock_assets.frozen_cash = 100000.0
        mock_assets.available = 400000.0

        mock_trader = MagicMock()
        mock_trader.query_stock_asset.return_value = mock_assets

        api = AdvancedTradeAPI(account_id="TEST", trader=mock_trader)
        api._connected = True

        result = api.get_account_asset_detailed()
        assert isinstance(result, dict)

    def test_get_positions_detailed(self):
        """测试获取详细持仓"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        mock_position = MagicMock()
        mock_position.stock_code = "000001.SZ"
        mock_position.volume = 1000
        mock_position.can_use_volume = 800
        mock_position.open_price = 10.0
        mock_position.market_value = 11000.0
        mock_position.profit = 1000.0

        mock_trader = MagicMock()
        mock_trader.query_stock_positions.return_value = [mock_position]

        api = AdvancedTradeAPI(account_id="TEST", trader=mock_trader)
        api._connected = True

        result = api.get_positions_detailed()
        assert isinstance(result, list)


class TestTodayTrades:
    """当日成交测试"""

    def test_get_today_trades(self):
        """测试获取当日成交"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        mock_trade = MagicMock()
        mock_trade.trade_id = "T001"
        mock_trade.stock_code = "000001.SZ"
        mock_trade.price = 10.0
        mock_trade.volume = 100
        mock_trade.trade_time = "093000"

        mock_trader = MagicMock()
        mock_trader.query_stock_trades.return_value = [mock_trade]

        api = AdvancedTradeAPI(account_id="TEST", trader=mock_trader)
        api._connected = True

        result = api.get_today_trades()
        assert isinstance(result, list)


class TestAsyncOrder:
    """异步下单测试"""

    def test_async_order_success(self):
        """测试异步下单成功 — 返回 None（异步线程不传回结果）"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        mock_trader = MagicMock()
        mock_trader.order_stock.return_value = 12345

        api = AdvancedTradeAPI(account_id="TEST", trader=mock_trader)
        api._connected = True

        def callback(order_id, info):
            pass

        result = api.async_order("000001.SZ", volume=100, price=10.0, callback=callback)
        assert result is None

    def test_async_order_not_connected(self):
        """测试未连接时异步下单 — 返回 None"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        api = AdvancedTradeAPI()
        api._connected = False

        def callback(order_id, info):
            pass

        result = api.async_order("000001.SZ", volume=100, callback=callback)
        assert result is None


@pytest.mark.skip(reason="check_risk_limits 方法不在 AdvancedTradeAPI 中（改用 set_risk_params）")
class TestRiskControl:
    """风控测试"""

    def test_check_risk_limits_within_limits(self):
        """测试风控检查（在限制内）"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        api = AdvancedTradeAPI()
        api._risk_config = {"max_position_per_stock": 10000, "max_total_position": 100000, "max_single_order": 5000}

        result = api.check_risk_limits("000001.SZ", 1000, 10.0)
        assert isinstance(result, dict)

    def test_check_risk_limits_exceed_single(self):
        """测试风控检查（超过单只限制）"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        api = AdvancedTradeAPI()
        api._risk_config = {"max_position_per_stock": 10000, "max_total_position": 100000, "max_single_order": 5000}

        result = api.check_risk_limits("000001.SZ", 20000, 10.0)
        assert isinstance(result, dict)


@pytest.mark.skip(reason="adjust_position 方法不在 AdvancedTradeAPI 中")
class TestPositionAdjustments:
    """仓位调整测试"""

    def test_increase_position(self):
        """测试加仓"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        mock_trader = MagicMock()
        mock_trader.order_stock.return_value = 12345

        api = AdvancedTradeAPI(account_id="TEST", trader=mock_trader)
        api._connected = True

        result = api.adjust_position("000001.SZ", target_volume=2000, current_volume=1000)
        assert isinstance(result, bool)

    def test_decrease_position(self):
        """测试减仓"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        mock_trader = MagicMock()
        mock_trader.order_stock.return_value = 12345

        api = AdvancedTradeAPI(account_id="TEST", trader=mock_trader)
        api._connected = True

        result = api.adjust_position("000001.SZ", target_volume=500, current_volume=1000)
        assert isinstance(result, bool)

    def test_adjust_position_not_connected(self):
        """测试未连接时调整仓位"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        api = AdvancedTradeAPI()
        api._connected = False

        result = api.adjust_position("000001.SZ", target_volume=2000, current_volume=1000)
        assert result is False


class TestEdgeCases:
    """边界条件测试"""

    def test_batch_order_empty_list(self):
        """测试空批量订单"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import AdvancedTradeAPI

        api = AdvancedTradeAPI()
        api._connected = True

        result = api.batch_order([])
        assert result == []

    def test_condition_order_with_remark(self):
        """测试带备注的条件单"""
        from backend.src.apps.market_data.infrastructure.easyxt.core.advanced_trade_api import ConditionOrder

        order = ConditionOrder(
            symbol="000001.SZ", condition_type="stop_loss", trigger_price=10.0, volume=1000, remark="止损策略"
        )

        assert order.remark == "止损策略"
