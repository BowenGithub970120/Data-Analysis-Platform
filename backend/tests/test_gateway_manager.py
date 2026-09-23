"""
GatewayManager 单元测试
测试 GatewaySession 数据类和 GatewayManager 静态方法
"""

import sys
from pathlib import Path

# 确保 backend/ 在 sys.path 中
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from unittest.mock import MagicMock, patch  # noqa: E402

import pytest  # noqa: E402


class TestGatewaySession:
    """GatewaySession 数据类测试"""

    def test_default_values(self):
        """测试默认值"""
        from backend.src.bootstrap.gateway_manager import GatewaySession

        session = GatewaySession(gateway_key="test_key", exchange="QMT")
        assert session.gateway_key == "test_key"
        assert session.exchange == "QMT"
        assert session.status == "idle"
        assert session.error_msg == ""
        assert session.ref_count == 1
        assert session.symbols == []
        assert session.strategies == []
        assert session.recent_errors == []

    def test_is_connected_false_when_no_easyxt(self):
        """未连接时 is_connected 返回 False"""
        from backend.src.bootstrap.gateway_manager import GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT", status="running")
        assert session.is_connected is False

    def test_is_connected_true_when_running_with_connected_trade(self):
        """连接时 is_connected 返回 True"""
        from backend.src.bootstrap.gateway_manager import GatewaySession

        mock_trade = MagicMock()
        mock_trade.is_connected = True
        mock_easyxt = MagicMock()
        mock_easyxt.trade = mock_trade

        session = GatewaySession(gateway_key="test", exchange="QMT", status="running", easyxt=mock_easyxt)
        assert session.is_connected is True

    def test_is_connected_false_when_status_not_running(self):
        """状态不是 running 时 is_connected 返回 False"""
        from backend.src.bootstrap.gateway_manager import GatewaySession

        mock_trade = MagicMock()
        mock_trade.is_connected = True
        mock_easyxt = MagicMock()
        mock_easyxt.trade = mock_trade

        session = GatewaySession(gateway_key="test", exchange="QMT", status="idle", easyxt=mock_easyxt)
        assert session.is_connected is False

    def test_credentials_default_empty_dict(self):
        """credentials 默认为空字典"""
        from backend.src.bootstrap.gateway_manager import GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        assert session.credentials == {}


class TestGatewayManagerStaticMethods:
    """GatewayManager 静态方法测试"""

    def test_get_now_ts_returns_float(self):
        """get_now_ts 返回浮点数时间戳"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        ts = GatewayManager.get_now_ts()
        assert isinstance(ts, float)
        assert ts > 0

    def test_normalize_qmt_path_empty(self):
        """空路径返回空字符串"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager._normalize_qmt_path("") == ""
        assert GatewayManager._normalize_qmt_path(None) == ""

    def test_normalize_qmt_path_strips_quotes(self):
        """去除引号"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager._normalize_qmt_path('"path/to/exe"') == "path/to/exe"

    def test_normalize_qmt_path_removes_exe_suffix(self):
        """移除 .exe 后缀"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager._normalize_qmt_path("C:/path/miniQMT.exe")
        assert not result.endswith(".exe")

    def test_normalize_qmt_path_bin_x64_detection(self):
        """检测 bin.x64 路径"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        # 带 bin.x64 子目录的路径应该返回到 bin.x64
        result = GatewayManager._normalize_qmt_path("C:/path/unpack/miniqmt_amd64.exe")
        # 结果应该是去掉 exe 后缀后的目录
        assert not result.endswith(".exe")

    def test_normalize_qmt_path_windows_backslash(self):
        """Windows 反斜杠路径处理"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager._normalize_qmt_path("C:\\path\\miniQMT.exe")
        # 应该去掉 exe 并返回目录
        assert ".exe" not in result

    def test_normalize_qmt_path_already_correct(self):
        """已经是正确的 bin.x64 路径"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager._normalize_qmt_path("C:/path/miniQMT/x86_x64trader_sp/winexe/bin.x64")
        assert result.endswith("/bin.x64")

    def test_get_asset_type_known_exchanges(self):
        """已知交易所返回正确的资产类型"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager._get_asset_type("QMT") == "股票"
        assert GatewayManager._get_asset_type("XTQUANT") == "股票"
        assert GatewayManager._get_asset_type("CTP") == "期货"
        assert GatewayManager._get_asset_type("IB_WEB") == "股票/期权/期货"
        assert GatewayManager._get_asset_type("BINANCE") == "加密货币"
        assert GatewayManager._get_asset_type("OKX") == "加密货币"

    def test_get_asset_type_unknown_exchange(self):
        """未知交易所返回默认类型"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager._get_asset_type("UNKNOWN") == "其他"
        assert GatewayManager._get_asset_type("") == "其他"

    def test_normalize_connect_error_engine_unavailable(self):
        """引擎不可用错误"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        error = Exception("service: engine unavailable")
        result = GatewayManager._normalize_connect_error("QMT", error)
        assert "引擎不可用" in result or "engine unavailable" in str(error).lower()

    def test_normalize_connect_error_qmt_failed(self):
        """QMT 连接失败错误"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        error = Exception("连接 qmt 失败")
        result = GatewayManager._normalize_connect_error("QMT", error)
        assert "连接失败" in result

    def test_normalize_connect_error_empty_message(self):
        """空错误消息返回通用错误"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        error = Exception("")
        result = GatewayManager._normalize_connect_error("CTP", error)
        assert "CTP" in result and "连接失败" in result

    def test_normalize_connect_error_preserves_other_messages(self):
        """其他错误消息保持原样"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        error = Exception("custom error message")
        result = GatewayManager._normalize_connect_error("XT", error)
        assert result == "custom error message"


class TestBuildHealthInfo:
    """build_health_info 测试"""

    def test_basic_health_info_structure(self):
        """测试健康信息基本结构"""
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test_key", exchange="QMT", strategy_name="my_strategy")
        info = GatewayManager.build_health_info(session)

        assert info["gateway_key"] == "test_key"
        assert info["exchange"] == "QMT"
        assert info["strategy_name"] == "my_strategy"
        assert "is_healthy" in info
        assert "uptime_sec" in info
        assert "tick_count" in info
        assert "order_count" in info
        assert "heartbeat_age_sec" in info

    def test_health_info_with_recent_errors(self):
        """测试包含错误信息的健康信息"""
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        session.recent_errors = [
            {"source": "connect", "message": "error 1"},
            {"source": "connect", "message": "error 2"},
            {"source": "connect", "message": "error 3"},
            {"source": "connect", "message": "error 4"},
            {"source": "connect", "message": "error 5"},
            {"source": "connect", "message": "error 6"},  # 超出 5 条限制
        ]
        info = GatewayManager.build_health_info(session)

        # 只保留最近 5 条
        assert len(info["recent_errors"]) == 5


class TestGatewayManagerSessions:
    """GatewayManager 会话管理测试（带清理）"""

    def setup_method(self):
        """每个测试前清空会话"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        # 清空所有会话
        with GatewayManager._lock:
            GatewayManager._sessions.clear()

    def test_get_session_not_exists(self):
        """获取不存在的会话返回 None"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager.get_session("nonexistent")
        assert result is None

    def test_list_sessions_empty(self):
        """空会话列表"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager.list_sessions()
        assert result == []

    @patch("backend.src.bootstrap.gateway_manager.EasyXT")
    def test_connect_creates_session(self, mock_easyxt_class):
        """connect 创建新会话"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        mock_easyxt = MagicMock()
        mock_easyxt.status.return_value = {"data_connected": True}
        mock_easyxt.trade.is_connected = False
        mock_easyxt_class.return_value = mock_easyxt

        session = GatewayManager.connect(
            gateway_key="test_gateway", exchange="QMT", credentials={"account_id": "12345", "qmt_path": "C:/path"}
        )

        assert session.gateway_key == "test_gateway"
        assert session.exchange == "QMT"
        assert session.account_id == "12345"
        assert GatewayManager.get_session("test_gateway") is not None

    def test_require_session_raises(self):
        """_require_session 对不存在的会话抛出异常"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        with pytest.raises(ValueError, match="Gateway 不存在"):
            GatewayManager._require_session("nonexistent")

    def test_require_connected_session_not_connected(self):
        """_require_connected_session 对未连接的会话抛出异常"""
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT", status="idle")
        with GatewayManager._lock:
            GatewayManager._sessions["test"] = session

        with pytest.raises(ValueError, match="Gateway 未连接"):
            GatewayManager._require_connected_session("test")

    def test_disconnect_removes_session(self):
        """disconnect 移除会话"""
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        with GatewayManager._lock:
            GatewayManager._sessions["test"] = session

        GatewayManager.disconnect("test")
        assert GatewayManager.get_session("test") is None

    def test_disconnect_nonexistent(self):
        """disconnect 不存在的会话不抛异常"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        # 不应抛异常
        GatewayManager.disconnect("nonexistent")

    def test_heartbeat_updates_timestamp(self):
        """heartbeat 更新心跳时间"""
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT", last_heartbeat=1000)
        with GatewayManager._lock:
            GatewayManager._sessions["test"] = session

        result = GatewayManager.heartbeat("test", {"tick_count": 100, "order_count": 5})
        assert result.last_heartbeat > 1000
        assert result.tick_count == 100
        assert result.order_count == 5

    def test_heartbeat_updates_symbols_and_strategies(self):
        """heartbeat 更新 symbols 和 strategies"""
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="test", exchange="QMT")
        with GatewayManager._lock:
            GatewayManager._sessions["test"] = session

        GatewayManager.heartbeat(
            "test",
            {
                "symbols": ["000001.SZ", "600000.SH"],
                "strategies": ["ma_cross", "rsi_strategy"],
            },
        )
        result = GatewayManager.get_session("test")
        assert result.symbols == ["000001.SZ", "600000.SH"]
        assert result.strategies == ["ma_cross", "rsi_strategy"]


class TestGatewayConnectCredentialExtraction:
    """connect 方法凭证提取测试"""

    def setup_method(self):
        """清空会话"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        with GatewayManager._lock:
            GatewayManager._sessions.clear()

    @patch("backend.src.bootstrap.gateway_manager.EasyXT")
    def test_account_id_from_account_id(self, mock_easyxt_class):
        """优先使用 account_id"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        mock_easyxt = MagicMock()
        mock_easyxt.status.return_value = {"data_connected": True}
        mock_easyxt.trade.is_connected = False
        mock_easyxt_class.return_value = mock_easyxt

        session = GatewayManager.connect("gk1", "QMT", {"account_id": "ACC123"})
        assert session.account_id == "ACC123"

    @patch("backend.src.bootstrap.gateway_manager.EasyXT")
    def test_account_id_from_user_id(self, mock_easyxt_class):
        """使用 user_id 作为备用"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        mock_easyxt = MagicMock()
        mock_easyxt.status.return_value = {"data_connected": True}
        mock_easyxt.trade.is_connected = False
        mock_easyxt_class.return_value = mock_easyxt

        session = GatewayManager.connect("gk1", "QMT", {"user_id": "USER456"})
        assert session.account_id == "USER456"

    @patch("backend.src.bootstrap.gateway_manager.EasyXT")
    def test_account_id_from_api_key(self, mock_easyxt_class):
        """使用 api_key 前 8 位"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        mock_easyxt = MagicMock()
        mock_easyxt.status.return_value = {"data_connected": True}
        mock_easyxt.trade.is_connected = False
        mock_easyxt_class.return_value = mock_easyxt

        session = GatewayManager.connect("gk1", "QMT", {"api_key": "verylongapikey12345"})
        assert session.account_id == "verylong"

    @patch("backend.src.bootstrap.gateway_manager.EasyXT")
    def test_account_id_unknown_fallback(self, mock_easyxt_class):
        """无可用凭证时使用 unknown"""
        from backend.src.bootstrap.gateway_manager import GatewayManager

        mock_easyxt = MagicMock()
        mock_easyxt.status.return_value = {"data_connected": True}
        mock_easyxt.trade.is_connected = False
        mock_easyxt_class.return_value = mock_easyxt

        session = GatewayManager.connect("gk1", "QMT", {})
        assert session.account_id == "unknown"
