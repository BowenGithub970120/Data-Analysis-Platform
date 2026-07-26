"""测试 GatewayService 层

覆盖 backend/services/gateway_service.py 的所有方法。
"""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class TestGatewayService(unittest.TestCase):
    """GatewayService 测试"""

    def setUp(self):
        """Patch GatewayManager 的所有 classmethod"""
        self.mock_session = MagicMock()
        self.mock_session.status = "connected"
        self.mock_session.error_msg = None
        self.mock_session.account_id = "ACC001"

        # Patch 具体的 classmethod 而非整个类
        self.patches = [
            patch("backend.core.gateway_manager.GatewayManager.list_sessions", return_value=[]),
            patch("backend.core.gateway_manager.GatewayManager.build_health_info", return_value={"status": "unknown"}),
            patch("backend.core.gateway_manager.GatewayManager.connect", return_value=self.mock_session),
            patch("backend.core.gateway_manager.GatewayManager.disconnect"),
            patch("backend.core.gateway_manager.GatewayManager.get_session", return_value=None),
            patch("backend.core.gateway_manager.GatewayManager.heartbeat"),
            patch("backend.core.gateway_manager.GatewayManager.get_account", return_value={"balance": 0}),
            patch("backend.core.gateway_manager.GatewayManager.get_positions", return_value=[]),
            patch("backend.core.gateway_manager.GatewayManager.get_orders", return_value=[]),
            patch("backend.core.gateway_manager.GatewayManager.submit_order", return_value="order-001"),
            patch("backend.core.gateway_manager.GatewayManager.cancel_order", return_value=True),
            patch("backend.core.gateway_manager.GatewayManager.set_stop_loss", return_value="cond-001"),
            patch("backend.core.gateway_manager.GatewayManager.set_stop_profit", return_value="cond-002"),
            patch("backend.core.gateway_manager.GatewayManager.get_condition_orders", return_value=[]),
            patch("backend.core.gateway_manager.GatewayManager.cancel_condition_order", return_value=True),
            patch("backend.core.gateway_manager.GatewayManager.get_now_ts", return_value=1715000000.0),
        ]
        for p in self.patches:
            p.start()
        from backend.src.apps.trading.infrastructure.gateway_service import GatewayService

        self.service = GatewayService()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_list_health_empty(self):
        """list_health - 无会话时返回空列表"""
        from backend.core import gateway_manager as gm

        gm.GatewayManager.list_sessions.return_value = []
        result = self.service.list_health()
        assert result == []

    def test_list_health_with_sessions(self):
        """list_health - 有会话时返回健康信息"""
        from backend.core import gateway_manager as gm

        mock_sess = MagicMock()
        gm.GatewayManager.list_sessions.return_value = [mock_sess]
        gm.GatewayManager.build_health_info.return_value = {"status": "active", "gateway_key": "test:ctp:acc1"}
        result = self.service.list_health()
        assert len(result) == 1
        assert result[0]["status"] == "active"

    def test_connect_success(self):
        """connect - 成功连接"""
        result = self.service.connect({"exchange_type": "CTP", "credentials": {"user_id": "test"}})
        assert result["state"] == "connected"
        assert "gateway_key" in result
        assert "CTP" in result["message"]

    def test_connect_unsupported_exchange(self):
        """connect - 不支持的交易所类型"""
        with self.assertRaises(ValueError) as ctx:
            self.service.connect({"exchange_type": "UNKNOWN"})
        assert "Unsupported exchange" in str(ctx.exception)

    def test_connect_error_status(self):
        """connect - Gateway 返回错误状态"""
        from backend.core import gateway_manager as gm

        mock_err = MagicMock()
        mock_err.status = "error"
        mock_err.error_msg = "连接超时"
        mock_err.account_id = None
        gm.GatewayManager.connect.return_value = mock_err
        with self.assertRaises(RuntimeError) as ctx:
            self.service.connect({"exchange_type": "CTP", "credentials": {"user_id": "test"}})
        assert "超时" in str(ctx.exception)

    def test_disconnect_success(self):
        """disconnect - 成功断开"""
        from backend.core import gateway_manager as gm

        gm.GatewayManager.get_session.return_value = MagicMock()
        result = self.service.disconnect("test:ctp:acc1")
        assert "gateway_key" in result
        gm.GatewayManager.disconnect.assert_called_once_with("test:ctp:acc1")

    def test_disconnect_not_found(self):
        """disconnect - Gateway 不存在"""
        from backend.core import gateway_manager as gm

        gm.GatewayManager.get_session.return_value = None
        with self.assertRaises(ValueError) as ctx:
            self.service.disconnect("nonexistent")
        assert "not found" in str(ctx.exception)

    def test_heartbeat(self):
        """heartbeat - 上报心跳"""
        from backend.core import gateway_manager as gm

        result = self.service.heartbeat("test:ctp:acc1", {"latency": 5})
        assert result["status"] == "ok"
        assert "timestamp" in result
        gm.GatewayManager.heartbeat.assert_called_once()

    def test_heartbeat_no_body(self):
        """heartbeat - 空 body"""
        result = self.service.heartbeat("test:ctp:acc1", None)
        assert result["status"] == "ok"

    def test_get_account(self):
        """get_account - 返回账户数据"""
        from backend.core import gateway_manager as gm

        gm.GatewayManager.get_account.return_value = {"balance": 100000}
        result = self.service.get_account("test:ctp:acc1")
        assert result["balance"] == 100000

    def test_get_positions(self):
        """get_positions - 返回持仓列表"""
        from backend.core import gateway_manager as gm

        gm.GatewayManager.get_positions.return_value = [{"symbol": "600000", "volume": 100}]
        result = self.service.get_positions("test:ctp:acc1")
        assert len(result) == 1
        assert result[0]["symbol"] == "600000"

    def test_get_orders(self):
        """get_orders - 返回委托列表"""
        from backend.core import gateway_manager as gm

        gm.GatewayManager.get_orders.return_value = []
        result = self.service.get_orders("test:ctp:acc1")
        assert result == []

    def test_submit_order(self):
        """submit_order - 提交委托"""
        from backend.core import gateway_manager as gm

        gm.GatewayManager.submit_order.return_value = "order-001"
        result = self.service.submit_order(
            "test:ctp:acc1", {"symbol": "600000", "volume": 100, "side": "BUY", "price": 10.0, "order_type": "LIMIT"}
        )
        assert result == "order-001"
        gm.GatewayManager.submit_order.assert_called_once()

    def test_cancel_order(self):
        """cancel_order - 撤单"""
        from backend.core import gateway_manager as gm

        gm.GatewayManager.cancel_order.return_value = True
        result = self.service.cancel_order("test:ctp:acc1", "order-001")
        assert result is True
        gm.GatewayManager.cancel_order.assert_called_once_with("test:ctp:acc1", "order-001")

    def test_set_stop_loss(self):
        """set_stop_loss - 设置止损单"""
        from backend.core import gateway_manager as gm

        gm.GatewayManager.set_stop_loss.return_value = "cond-001"
        result = self.service.set_stop_loss(
            "test:ctp:acc1", {"symbol": "600000", "trigger_price": 9.0, "volume": 100, "remark": "止损"}
        )
        assert result == "cond-001"

    def test_set_stop_profit(self):
        """set_stop_profit - 设置止盈单"""
        from backend.core import gateway_manager as gm

        gm.GatewayManager.set_stop_profit.return_value = "cond-002"
        result = self.service.set_stop_profit(
            "test:ctp:acc1", {"symbol": "600000", "trigger_price": 12.0, "volume": 100}
        )
        assert result == "cond-002"

    def test_get_condition_orders(self):
        """get_condition_orders - 获取条件单"""
        from backend.core import gateway_manager as gm

        gm.GatewayManager.get_condition_orders.return_value = []
        result = self.service.get_condition_orders("test:ctp:acc1", "600000")
        assert result == []
        gm.GatewayManager.get_condition_orders.assert_called_once()

    def test_cancel_condition_order(self):
        """cancel_condition_order - 取消条件单"""
        from backend.core import gateway_manager as gm

        gm.GatewayManager.cancel_condition_order.return_value = True
        result = self.service.cancel_condition_order("test:ctp:acc1", "cond-001")
        assert result is True


if __name__ == "__main__":
    unittest.main()
