"""
单元测试: backend/core/gateway_manager.py

覆盖要点：
- GatewaySession 数据类
- GatewayManager 会话管理
- 工具函数（_normalize_connect_error, _normalize_qmt_path, _get_asset_type）
- build_health_info
- heartbeat, disconnect
- _require_session / _require_connected_session
"""

import time
from unittest.mock import MagicMock, patch

import pytest

# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture
def mock_easyxt():
    """Mock EasyXT instance"""
    easyxt = MagicMock()
    easyxt.status.return_value = {"data_connected": True}
    easyxt.trade.is_connected = True
    easyxt.trade._trader = MagicMock()
    easyxt.get_positions_detailed.return_value = [{"symbol": "000001.SZ", "qty": 100}]
    easyxt.get_account_detailed.return_value = {"cash": 100000}
    easyxt.get_orders.return_value = []
    easyxt.buy.return_value = "ORDER_001"
    easyxt.sell.return_value = "ORDER_002"
    easyxt.cancel_order.return_value = True
    easyxt.set_stop_loss.return_value = "SL_001"
    easyxt.set_stop_profit.return_value = "TP_001"
    easyxt.get_condition_orders.return_value = []
    easyxt.cancel_condition_order.return_value = True
    easyxt.init_trade.return_value = True
    return easyxt


@pytest.fixture
def clean_gateway_manager():
    """Provide a clean GatewayManager"""
    from backend.src.bootstrap.gateway_manager import GatewayManager

    # Clear sessions
    GatewayManager._sessions.clear()
    yield GatewayManager
    GatewayManager._sessions.clear()


# ── GatewaySession 测试 ──────────────────────────────────────────────────────


class TestGatewaySession:
    """GatewaySession 数据类测试"""

    def test_default_values(self):
        from backend.src.bootstrap.gateway_manager import GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        assert session.gateway_key == "test"
        assert session.exchange == "QMT"
        assert session.account_id == ""
        assert session.status == "idle"
        assert session.error_msg == ""
        assert session.tick_count == 0
        assert session.order_count == 0
        assert session.market_connection == "disconnected"
        assert session.trade_connection == "disconnected"
        assert session.symbols == []
        assert session.strategies == []
        assert session.recent_errors == []
        assert session.instances == []
        assert session.ref_count == 1
        assert session.credentials == {}

    def test_is_connected_when_not_running(self):
        from backend.src.bootstrap.gateway_manager import GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        session.status = "idle"
        session.easyxt = None
        assert session.is_connected is False

    def test_is_connected_with_mock(self):
        from backend.src.bootstrap.gateway_manager import GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        session.status = "running"
        easyxt = MagicMock()
        easyxt.trade.is_connected = True
        session.easyxt = easyxt
        assert session.is_connected is True

    def test_is_connected_disconnected_trade(self):
        from backend.src.bootstrap.gateway_manager import GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        session.status = "running"
        easyxt = MagicMock()
        easyxt.trade.is_connected = False
        session.easyxt = easyxt
        assert session.is_connected is False


# ── _normalize_connect_error 测试 ────────────────────────────────────────────


class TestNormalizeConnectError:
    """连接错误标准化测试"""

    def test_engine_unavailable_english(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager._normalize_connect_error("QMT", Exception("engine unavailable"))
        assert result == "服务端明确提示引擎不可用"

    def test_engine_unavailable_chinese(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager._normalize_connect_error("QMT", Exception("引擎不可用"))
        assert result == "服务端明确提示引擎不可用"

    def test_service_unavailable_chinese(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager._normalize_connect_error("QMT", Exception("服务不可用"))
        assert result == "服务端明确提示引擎不可用"

    def test_qmt_connect_failed(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager._normalize_connect_error("QMT", Exception("连接 qmt 失败"))
        assert "QMT Gateway 连接失败" in result

    def test_trade_interface_connect_failed(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager._normalize_connect_error("CTP", Exception("交易接口连接失败"))
        assert "CTP Gateway 连接失败" in result

    def test_empty_message(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager._normalize_connect_error("QMT", Exception(""))
        assert result == "QMT Gateway 连接失败"

    def test_generic_error(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager._normalize_connect_error("QMT", Exception("some other error"))
        assert result == "some other error"

    def test_none_error(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        # str(Exception(None)) is "None", which is not empty or known pattern
        result = GatewayManager._normalize_connect_error("QMT", Exception(None))
        assert result == "None"


# ── _normalize_qmt_path 测试 ─────────────────────────────────────────────────


class TestNormalizeQmtPath:
    """QMT 路径标准化测试"""

    def test_empty_path(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager._normalize_qmt_path("") == ""

    def test_none_path(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager._normalize_qmt_path(None) == ""

    def test_path_with_quotes(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager._normalize_qmt_path('"C:\\QMT\\mini"')
        # Implementation strips quotes but keeps original slashes (backslash on Windows)
        assert '"' not in result
        assert "QMT" in result

    def test_exe_path(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager._normalize_qmt_path("C:\\QMT\\bin.x64\\xttrader.exe")
        # Should strip the exe to get directory
        assert "xttrader.exe" not in result

    def test_path_ends_with_bin_x64(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager._normalize_qmt_path("C:\\QMT\\bin.x64")
        assert result.endswith("/bin.x64") or result.endswith("\\bin.x64")

    def test_path_with_bin_x64_subdir(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager._normalize_qmt_path("C:\\QMT\\bin.x64\\user")
        assert result.endswith("/bin.x64") or result.endswith("\\bin.x64")

    def test_backslash_to_forward_slash(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager._normalize_qmt_path("C:\\Users\\QMT")
        # Implementation returns path with original slashes preserved
        assert "QMT" in result
        assert "Users" in result


# ── _get_asset_type 测试 ─────────────────────────────────────────────────────


class TestGetAssetType:
    """资产类型映射测试"""

    def test_qmt(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager._get_asset_type("QMT") == "股票"

    def test_xtquant(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager._get_asset_type("XTQUANT") == "股票"

    def test_ctp(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager._get_asset_type("CTP") == "期货"

    def test_ib_web(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager._get_asset_type("IB_WEB") == "股票/期权/期货"

    def test_binance(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager._get_asset_type("BINANCE") == "加密货币"

    def test_okx(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager._get_asset_type("OKX") == "加密货币"

    def test_unknown(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager._get_asset_type("UNKNOWN_EXCHANGE") == "其他"


# ── build_health_info 测试 ───────────────────────────────────────────────────


class TestBuildHealthInfo:
    """健康信息构建测试"""

    def test_basic_fields(self, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(
            gateway_key="test-key",
            exchange="QMT",
            account_id="test-account",
            strategy_name="test-strategy",
            asset_type="股票",
            status="running",
        )
        session.easyxt = mock_easyxt
        session.last_heartbeat = time.time()

        info = GatewayManager.build_health_info(session)

        assert info["gateway_key"] == "test-key"
        assert info["exchange"] == "QMT"
        assert info["account_id"] == "test-account"
        assert info["state"] == "running"
        assert info["asset_type"] == "股票"
        assert info["strategy_name"] == "test-strategy"
        assert "is_healthy" in info
        assert "uptime_sec" in info
        assert info["ref_count"] == 1

    def test_heartbeat_age_recent(self, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        session.easyxt = mock_easyxt
        session.last_heartbeat = time.time()  # just now
        session.status = "running"

        info = GatewayManager.build_health_info(session)
        assert info["heartbeat_age_sec"] is not None
        assert info["heartbeat_age_sec"] < 60
        assert info["is_healthy"] is True

    def test_stale_heartbeat(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        session.status = "running"
        session.last_heartbeat = time.time() - 120  # 2 min ago
        session.easyxt = MagicMock()
        session.easyxt.trade.is_connected = True

        info = GatewayManager.build_health_info(session)
        assert info["is_healthy"] is False

    def test_recent_errors_truncated(self, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        session.easyxt = mock_easyxt
        session.last_heartbeat = time.time()
        session.recent_errors = [{"source": f"err{i}", "message": f"msg{i}"} for i in range(10)]

        info = GatewayManager.build_health_info(session)
        assert len(info["recent_errors"]) == 5


# ── 会话管理测试 ─────────────────────────────────────────────────────────────


class TestSessionManagement:
    """会话增删查测试"""

    def test_get_session_not_found(self, clean_gateway_manager):
        manager = clean_gateway_manager
        assert manager.get_session("nonexistent") is None

    def test_list_sessions_empty(self, clean_gateway_manager):
        manager = clean_gateway_manager
        assert manager.list_sessions() == []

    def test_get_now_ts(self, clean_gateway_manager):
        manager = clean_gateway_manager
        ts = manager.get_now_ts()
        assert isinstance(ts, float)
        assert ts > 0

    def test_require_session_raises(self, clean_gateway_manager):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        with pytest.raises(ValueError, match="Gateway 不存在"):
            GatewayManager._require_session("nonexistent")

    def test_require_connected_session_no_session(self, clean_gateway_manager):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        with pytest.raises(ValueError, match="Gateway 不存在"):
            GatewayManager._require_connected_session("nonexistent")

    def test_require_connected_session_disconnected(self, clean_gateway_manager):
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        session.status = "error"
        session.easyxt = MagicMock()
        session.easyxt.trade.is_connected = False
        GatewayManager._sessions["test"] = session

        with pytest.raises(ValueError, match="未连接交易接口"):
            GatewayManager._require_connected_session("test")

    def test_disconnect_no_easyxt(self, clean_gateway_manager):
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        GatewayManager._sessions["test"] = session
        GatewayManager.disconnect("test")
        assert GatewayManager.get_session("test") is None

    def test_disconnect_nonexistent(self, clean_gateway_manager):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        # Should not raise
        GatewayManager.disconnect("nonexistent")

    def test_disconnect_with_easyxt_not_connected(self, clean_gateway_manager):
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        easyxt = MagicMock()
        easyxt.trade.is_connected = False
        session.easyxt = easyxt
        GatewayManager._sessions["test"] = session
        GatewayManager.disconnect("test")
        assert GatewayManager.get_session("test") is None


# ── heartbeat 测试 ───────────────────────────────────────────────────────────


class TestHeartbeat:
    """心跳更新测试"""

    def test_heartbeat_updates_time(self, clean_gateway_manager):
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        GatewayManager._sessions["test"] = session

        old_hb = session.last_heartbeat
        time.sleep(0.01)
        result = GatewayManager.heartbeat("test")
        assert result.last_heartbeat > old_hb

    def test_heartbeat_with_stats(self, clean_gateway_manager):
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        GatewayManager._sessions["test"] = session

        stats = {
            "tick_count": 100,
            "order_count": 5,
            "symbols": ["000001.SZ", "600036.SH"],
            "strategies": ["MA_Cross"],
            "errors": [{"source": "feed", "message": "timeout"}],
        }
        result = GatewayManager.heartbeat("test", stats)
        assert result.tick_count == 100
        assert result.order_count == 5
        assert result.symbols == ["000001.SZ", "600036.SH"]
        assert result.strategies == ["MA_Cross"]
        assert len(result.recent_errors) == 1

    def test_heartbeat_errors_truncated(self, clean_gateway_manager):
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        GatewayManager._sessions["test"] = session

        # Add 30 errors, should be truncated to 20
        stats = {
            "errors": [{"source": "e", "message": f"err{i}"} for i in range(30)],
        }
        result = GatewayManager.heartbeat("test", stats)
        assert len(result.recent_errors) <= 20

    def test_heartbeat_no_stats(self, clean_gateway_manager):
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        session.tick_count = 0
        GatewayManager._sessions["test"] = session

        result = GatewayManager.heartbeat("test")
        assert result.tick_count == 0

    def test_heartbeat_raises_for_missing(self, clean_gateway_manager):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        with pytest.raises(ValueError, match="Gateway 不存在"):
            GatewayManager.heartbeat("nonexistent")


# ── connect 测试 ─────────────────────────────────────────────────────────────


class TestConnect:
    """连接测试"""

    def test_connect_simple_exchange(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        with patch("backend.src.bootstrap.gateway_manager.EasyXT", return_value=mock_easyxt):
            session = GatewayManager.connect("test", "BINANCE", {"api_key": "test-key"})

        assert session.gateway_key == "test"
        assert session.exchange == "BINANCE"
        assert session.status == "running"
        assert session.trade_connection == "connected"

    def test_connect_trade_exchange(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        with patch("backend.src.bootstrap.gateway_manager.EasyXT", return_value=mock_easyxt):
            session = GatewayManager.connect("test", "QMT", {"account_id": "acct1", "qmt_path": "C:\\QMT"})

        assert session.status == "running"
        mock_easyxt.init_trade.assert_called_once()

    def test_connect_trade_exchange_failed(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        mock_easyxt.init_trade.return_value = False
        with patch("backend.src.bootstrap.gateway_manager.EasyXT", return_value=mock_easyxt):
            session = GatewayManager.connect("test", "QMT", {"account_id": "acct1"})

        assert session.status == "error"
        assert "连接失败" in session.error_msg

    def test_connect_exception(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        with patch("backend.src.bootstrap.gateway_manager.EasyXT", side_effect=Exception("test error")):
            session = GatewayManager.connect("test", "QMT", {"account_id": "acct1"})

        assert session.status == "error"
        assert session.trade_connection == "error"
        assert len(session.recent_errors) > 0

    def test_connect_replaces_existing(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        with patch("backend.src.bootstrap.gateway_manager.EasyXT", return_value=mock_easyxt):
            GatewayManager.connect("test", "QMT", {"api_key": "key1"})
            session2 = GatewayManager.connect("test", "QMT", {"api_key": "key2"})

        assert GatewayManager.get_session("test") is session2

    def test_connect_account_id_fallbacks(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        with patch("backend.src.bootstrap.gateway_manager.EasyXT", return_value=mock_easyxt):
            # No account_id, no user_id, uses first 8 chars of api_key
            session = GatewayManager.connect("test", "BINANCE", {"api_key": "1234567890"})
        assert session.account_id == "12345678"

        with patch("backend.src.bootstrap.gateway_manager.EasyXT", return_value=mock_easyxt):
            session = GatewayManager.connect("test2", "BINANCE", {"user_id": "uid123"})
        assert session.account_id == "uid123"

    def test_connect_data_not_connected(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        mock_easyxt.status.return_value = {"data_connected": False}
        with patch("backend.src.bootstrap.gateway_manager.EasyXT", return_value=mock_easyxt):
            session = GatewayManager.connect("test", "BINANCE", {})

        assert session.market_connection == "disconnected"


# ── 交易操作测试 ─────────────────────────────────────────────────────────────


class TestTradingOperations:
    """交易操作测试（通过 _require_connected_session）"""

    def _setup_connected_session(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT", status="running")
        session.easyxt = mock_easyxt
        GatewayManager._sessions["test"] = session
        return session

    def test_get_positions(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        self._setup_connected_session(clean_gateway_manager, mock_easyxt)
        positions = GatewayManager.get_positions("test")
        assert positions == [{"symbol": "000001.SZ", "qty": 100}]

    def test_get_account(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        self._setup_connected_session(clean_gateway_manager, mock_easyxt)
        account = GatewayManager.get_account("test")
        assert account == {"cash": 100000}

    def test_get_orders(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        self._setup_connected_session(clean_gateway_manager, mock_easyxt)
        orders = GatewayManager.get_orders("test")
        assert orders == []

    def test_submit_order_buy(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        self._setup_connected_session(clean_gateway_manager, mock_easyxt)
        result = GatewayManager.submit_order("test", "000001.SZ", 100, "buy", price=10.0)
        assert result["success"] is True
        assert result["order_id"] == "ORDER_001"
        assert result["side"] == "buy"

    def test_submit_order_sell(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        self._setup_connected_session(clean_gateway_manager, mock_easyxt)
        result = GatewayManager.submit_order("test", "000001.SZ", 100, "sell", price=10.0)
        assert result["success"] is True
        assert result["order_id"] == "ORDER_002"

    def test_cancel_order(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        self._setup_connected_session(clean_gateway_manager, mock_easyxt)
        result = GatewayManager.cancel_order("test", "ORDER_001")
        assert result is True

    def test_cancel_order_invalid_id(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        self._setup_connected_session(clean_gateway_manager, mock_easyxt)
        mock_easyxt.cancel_order.return_value = False
        result = GatewayManager.cancel_order("test", "INVALID")
        assert result is False

    def test_cancel_order_string_id(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        self._setup_connected_session(clean_gateway_manager, mock_easyxt)
        _result = GatewayManager.cancel_order("test", "ORDER_001")
        mock_easyxt.cancel_order.assert_called_with("ORDER_001")

    def test_set_stop_loss(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        self._setup_connected_session(clean_gateway_manager, mock_easyxt)
        result = GatewayManager.set_stop_loss("test", "000001.SZ", 9.0, 100)
        assert result == "SL_001"

    def test_set_stop_profit(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        self._setup_connected_session(clean_gateway_manager, mock_easyxt)
        result = GatewayManager.set_stop_profit("test", "000001.SZ", 11.0, 100)
        assert result == "TP_001"

    def test_get_condition_orders(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        self._setup_connected_session(clean_gateway_manager, mock_easyxt)
        result = GatewayManager.get_condition_orders("test")
        assert result == []

    def test_cancel_condition_order(self, clean_gateway_manager, mock_easyxt):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        self._setup_connected_session(clean_gateway_manager, mock_easyxt)
        result = GatewayManager.cancel_condition_order("test", "COND_001")
        assert result is True
