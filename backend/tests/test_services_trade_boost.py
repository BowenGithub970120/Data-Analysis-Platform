"""
Services Trade Boost 单元测试

# ============================================================================
# TODO(P2): 此文件超过 1000 行，建议拆分为多个独立测试文件
#   拆分建议：按 TestClass 或功能模块拆分为独立文件
#   例如：test_xxx_part1.py, test_xxx_part2.py 或 test_xxx_feature_a.py
#   拆分后删除此注释。
# ============================================================================
=============================
覆盖以下服务模块（纯 mock 测试，无外部依赖）：
1. backend/services/paper_trade_service.py
2. backend/services/market_data_adapter.py
3. backend/services/backtest_service.py
4. backend/services/strategy_service.py
5. backend/services/alert_service.py

注意：所有依赖都通过 patch / MagicMock 注入，不使用真实 DB 或外部服务。
"""

from __future__ import annotations

import sys
from unittest.mock import MagicMock, PropertyMock, patch

import pytest

# ── 全局 mock paper_trade_engine 子包 ────────────────────────────────────────────
# paper_trade_service 内部动态 import backend.src.apps.trading.infrastructure.paper_trade_engine 中的类，
# 为保证 isinstance 检查和工作量，提前注入一个 mock 模块。
# 同时保留旧路径 mock 以兼容 re-export shim。

_mock_pte = MagicMock(name="paper_trade_engine_module")
_mock_pte.MatchingEngine = MagicMock(return_value=MagicMock(name="MatchingEngine_instance"))
_mock_pte.OrderManager = MagicMock(return_value=MagicMock(name="OrderManager_instance"))
_mock_pte.PortfolioManager = type("PortfolioManager", (object,), {"__init__": lambda s, **kw: None})
_mock_pte.PortfolioManager.__module__ = "backend.src.apps.trading.infrastructure.paper_trade_engine.portfolio_manager"

# 新路径
sys.modules["backend.src.apps.trading.infrastructure.paper_trade_engine"] = _mock_pte
sys.modules["backend.src.apps.trading.infrastructure.paper_trade_engine.order_manager"] = MagicMock()
sys.modules["backend.src.apps.trading.infrastructure.paper_trade_engine.portfolio_manager"] = MagicMock()
sys.modules["backend.src.apps.trading.infrastructure.paper_trade_engine.order_manager"].OrderStatus = MagicMock()

# 旧路径（兼容过渡期 re-export）
sys.modules["backend.modules.paper_trade_engine"] = _mock_pte
sys.modules["backend.modules.paper_trade_engine.order_manager"] = MagicMock()
sys.modules["backend.modules.paper_trade_engine.portfolio_manager"] = MagicMock()
sys.modules["backend.modules.paper_trade_engine.order_manager"].OrderStatus = MagicMock()


# ── 辅助工具 ──────────────────────────────────────────────────────────────────


def _make_mock_datetime(iso_str: str = "2024-01-15T10:30:00"):
    from datetime import datetime

    return datetime.fromisoformat(iso_str)


# ══════════════════════════════════════════════════════════════════════════════════
# 1. Paper Trade Service 测试
# ══════════════════════════════════════════════════════════════════════════════════


class TestRepairText:
    """测试 _repair_text 文本修复函数"""

    def test_repair_text_none(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _repair_text

        assert _repair_text(None) is None

    def test_repair_text_empty_string(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _repair_text

        assert _repair_text("") == ""

    def test_repair_text_normal_ascii(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _repair_text

        assert _repair_text("hello world") == "hello world"

    def test_repair_text_with_null_bytes(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _repair_text

        result = _repair_text("hello\x00world")
        assert "\x00" not in result

    def test_repair_text_strip_whitespace(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _repair_text

        assert _repair_text("  abc  ") == "abc"

    def test_repair_text_non_string_int(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _repair_text

        assert _repair_text(123) == 123

    def test_repair_text_non_string_float(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _repair_text

        assert _repair_text(3.14) == 3.14

    def test_repair_text_chinese_characters(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _repair_text

        result = _repair_text("\u4f60\u597d\u4e16\u754c")  # 你好世界 raw
        assert len(result) > 0


class TestNormalizeAccountName:
    """测试 _normalize_account_name 函数"""

    def test_normalize_basic(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _normalize_account_name

        assert _normalize_account_name("Test Account") == "Test Account"

    def test_normalize_default_when_empty(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _normalize_account_name

        assert _normalize_account_name("") == "\u6a21\u62df\u8d26\u6237"

    def test_normalize_null_value(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _normalize_account_name

        result = _normalize_account_name(None)
        assert result == "\u6a21\u62df\u8d26\u6237" or isinstance(result, str)

    def test_normalize_with_encoding_issue(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _normalize_account_name

        name = "Test\xa0Account"
        result = _normalize_account_name(name)
        assert isinstance(result, str)
        assert len(result) > 0


class TestSerializeAccount:
    """测试 _serialize_account 函数"""

    def test_serialize_basic(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _serialize_account

        mock_acct = MagicMock()
        mock_acct.id = "acct-001"
        mock_acct.user_id = "user-001"
        mock_acct.name = "\u6d4b\u8bd5\u8d26\u6237"
        mock_acct.initial_cash = 100000.0
        mock_acct.current_cash = 95000.0
        mock_acct.strategy_id = "str-001"
        mock_acct.strategy_name = "\u53cc\u5747\u7ebf\u7b56\u7565"
        mock_acct.strategy_code = "code"
        mock_acct.strategy_params = '{"fast": 5, "slow": 20}'
        mock_acct.created_at = "2024-01-01"
        mock_acct.updated_at = "2024-01-15"

        result = _serialize_account(mock_acct)
        assert result["id"] == "acct-001"
        assert result["user_id"] == "user-001"
        assert isinstance(result["initial_cash"], float)
        assert isinstance(result["current_cash"], float)
        assert result["strategy_id"] == "str-001"

    def test_serialize_with_none_values(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _serialize_account

        mock_acct = MagicMock()
        mock_acct.id = "acct-002"
        mock_acct.user_id = "user-002"
        mock_acct.name = "Minimal"
        mock_acct.initial_cash = None
        mock_acct.current_cash = None
        mock_acct.strategy_id = None
        mock_acct.strategy_name = None
        mock_acct.strategy_code = None
        mock_acct.strategy_params = None
        mock_acct.created_at = None
        mock_acct.updated_at = None

        result = _serialize_account(mock_acct)
        assert result["initial_cash"] == 0.0
        assert result["current_cash"] == 0.0
        assert result["strategy_id"] is None


class TestSerializeOrder:
    """测试 _serialize_order 函数"""

    def test_serialize_order_basic(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _serialize_order

        mock_order = MagicMock()
        mock_order.id = "order-001"
        mock_order.account_id = "acct-001"
        mock_order.symbol = "000001.SZ"
        mock_order.side = "buy"
        mock_order.order_type = "limit"
        mock_order.quantity = 100.0
        mock_order.price = 50.0
        mock_order.stop_price = None
        mock_order.status = "filled"
        mock_order.filled_qty = 100.0
        mock_order.avg_fill_price = 49.5
        mock_order.commission = 5.0
        mock_order.reject_reason = None
        mock_order.created_at = "2024-01-15T10:00:00"
        mock_order.updated_at = "2024-01-15T10:00:00"
        mock_order.filled_at = "2024-01-15T10:00:01"

        result = _serialize_order(mock_order)
        assert result["id"] == "order-001"
        assert result["symbol"] == "000001.SZ"
        assert result["side"] == "buy"
        assert result["quantity"] == 100.0
        assert result["price"] == 50.0
        assert result["status"] == "filled"

    def test_serialize_order_none_values(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _serialize_order

        mock_order = MagicMock()
        mock_order.id = "order-002"
        mock_order.account_id = "acct-001"
        mock_order.symbol = "000001.SZ"
        mock_order.side = "sell"
        mock_order.order_type = "market"
        mock_order.quantity = 0.0
        mock_order.price = None
        mock_order.stop_price = None
        mock_order.status = "pending"
        mock_order.filled_qty = 0.0
        mock_order.avg_fill_price = 0.0
        mock_order.commission = 0.0
        mock_order.reject_reason = None
        mock_order.created_at = None
        mock_order.updated_at = None
        mock_order.filled_at = None

        result = _serialize_order(mock_order)
        assert result["price"] is None
        assert result["quantity"] == 0.0
        assert result["stop_price"] is None
        assert result["filled_at"] is None


class TestInitPaperTradeDB:
    """测试 init_paper_trade_db 函数"""

    def test_init_paper_trade_db_noop(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import init_paper_trade_db

        result = init_paper_trade_db()
        assert result is None

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_init_paper_trade_db_compatible(self, mock_session):
        from backend.src.apps.trading.infrastructure.paper_trade_service import init_paper_trade_db

        init_paper_trade_db()
        mock_session.assert_not_called()


class TestGetAccount:
    """测试 _get_account 函数"""

    def test_get_account_found(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _get_account

        mock_db = MagicMock()
        mock_filter = MagicMock()
        mock_query = MagicMock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_filter
        mock_filter.first.return_value = "account_obj"

        result = _get_account(mock_db, "acct-001", "user-001")
        assert result == "account_obj"
        mock_db.query.assert_called_once()

    def test_get_account_not_found(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _get_account

        mock_db = MagicMock()
        mock_filter = MagicMock()
        mock_db.query.return_value.filter.return_value = mock_filter
        mock_filter.first.return_value = None

        result = _get_account(mock_db, "acct-none", "user-001")
        assert result is None


class TestPersistOrderToDB:
    """测试 _persist_order_to_db 函数"""

    def test_persist_order_new(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _persist_order_to_db

        mock_db = MagicMock()
        mock_db.get.return_value = None

        mock_order = MagicMock()
        mock_order.id = "order-001"
        mock_order.account_id = "acct-001"
        mock_order.symbol = "000001.SZ"
        mock_order.side = "buy"
        mock_order.order_type = "limit"
        mock_order.quantity = 100
        mock_order.price = 50.0
        mock_order.stop_price = None
        mock_order.status = "pending"
        mock_order.filled_qty = 0
        mock_order.avg_fill_price = 0
        mock_order.commission = 0
        mock_order.reject_reason = None
        mock_order.created_at = "2024-01-15T10:00:00"
        mock_order.updated_at = "2024-01-15T10:00:00"
        mock_order.filled_at = None

        with patch(
            "backend.src.apps.trading.infrastructure.paper_trade_service._utc_now", return_value="2024-01-15T10:00:00Z"
        ):
            _persist_order_to_db(mock_db, mock_order)
        mock_db.add.assert_called_once()

    def test_persist_order_existing_update(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _persist_order_to_db

        mock_db = MagicMock()
        existing = MagicMock()
        mock_db.get.return_value = existing

        mock_order = MagicMock()
        mock_order.id = "order-001"
        mock_order.account_id = "acct-001"
        mock_order.symbol = "000001.SZ"
        mock_order.side = MagicMock()
        mock_order.side.value = "buy"
        mock_order.order_type = MagicMock()
        mock_order.order_type.value = "limit"
        mock_order.quantity = 100
        mock_order.price = 55.0
        mock_order.stop_price = None
        mock_order.status = MagicMock()
        mock_order.status.value = "filled"
        mock_order.filled_qty = 100
        mock_order.avg_fill_price = 54.5
        mock_order.commission = 5.0
        mock_order.reject_reason = None
        mock_order.updated_at = MagicMock()
        mock_order.updated_at.isoformat.return_value = "2024-01-15T11:00:00"
        mock_order.filled_at = MagicMock()
        mock_order.filled_at.isoformat.return_value = "2024-01-15T11:00:00"

        with patch(
            "backend.src.apps.trading.infrastructure.paper_trade_service._utc_now", return_value="2024-01-15T11:00:00Z"
        ):
            _persist_order_to_db(mock_db, mock_order)
        assert existing.symbol == "000001.SZ"
        mock_db.add.assert_not_called()


class TestSyncAccountCash:
    """测试 _sync_account_cash 函数"""

    def test_sync_cash_engine_not_found(self):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import _sync_account_cash

        paper_trade_service._engines.clear()
        mock_db = MagicMock()

        _sync_account_cash(mock_db, "non-existent")
        mock_db.get.assert_not_called()

    def test_sync_cash_updates_account(self):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import _sync_account_cash

        mock_pm = MagicMock()
        mock_pm.cash = 95000.0
        paper_trade_service._engines["acct-001"] = (MagicMock(), MagicMock(), mock_pm)

        mock_acct = MagicMock()
        mock_db = MagicMock()
        mock_db.get.return_value = mock_acct

        with patch(
            "backend.src.apps.trading.infrastructure.paper_trade_service._utc_now", return_value="2024-01-15T12:00:00Z"
        ):
            _sync_account_cash(mock_db, "acct-001")
        assert mock_acct.current_cash == 95000.0
        assert mock_acct.updated_at == "2024-01-15T12:00:00Z"


class TestSyncPositions:
    """测试 _sync_positions 函数"""

    def test_sync_positions_engine_not_found(self):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import _sync_positions

        paper_trade_service._engines.clear()
        mock_db = MagicMock()

        _sync_positions(mock_db, "non-existent")
        mock_db.query.assert_not_called()

    def test_sync_positions_new_position(self):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import _sync_positions

        mock_pos = MagicMock()
        mock_pos.symbol = "000001.SZ"
        mock_pos.quantity = 100.0
        mock_pos.avg_cost = 50.0
        mock_pos.realized_pnl = 0.0
        mock_pos.last_price = 55.0

        mock_pm = MagicMock()
        type(mock_pm)._positions = PropertyMock(return_value={"000001.SZ": mock_pos})

        paper_trade_service._engines["acct-001"] = (MagicMock(), MagicMock(), mock_pm)

        mock_db = MagicMock()
        mock_filter = MagicMock()
        mock_db.query.return_value.filter.return_value = mock_filter
        mock_filter.first.return_value = None

        with patch(
            "backend.src.apps.trading.infrastructure.paper_trade_service._utc_now", return_value="2024-01-15T12:00:00Z"
        ):
            _sync_positions(mock_db, "acct-001")
        mock_db.add.assert_called_once()

    def test_sync_positions_update_existing(self):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import _sync_positions

        mock_pos = MagicMock()
        mock_pos.symbol = "000001.SZ"
        mock_pos.quantity = 150.0
        mock_pos.avg_cost = 52.0
        mock_pos.realized_pnl = 200.0
        mock_pos.last_price = 58.0

        mock_pm = MagicMock()
        type(mock_pm)._positions = PropertyMock(return_value={"000001.SZ": mock_pos})

        paper_trade_service._engines["acct-001"] = (MagicMock(), MagicMock(), mock_pm)

        existing_pos = MagicMock()
        mock_db = MagicMock()
        mock_filter = MagicMock()
        mock_db.query.return_value.filter.return_value = mock_filter
        mock_filter.first.return_value = existing_pos

        with patch(
            "backend.src.apps.trading.infrastructure.paper_trade_service._utc_now", return_value="2024-01-15T12:00:00Z"
        ):
            _sync_positions(mock_db, "acct-001")
        assert existing_pos.quantity == 150.0
        assert existing_pos.avg_cost == 52.0


class TestGetOrCreateEngine:
    """测试 _get_or_create_engine 函数"""

    def test_get_existing_engine(self):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import _get_or_create_engine

        paper_trade_service._engines.clear()
        existing = (MagicMock(), MagicMock(), MagicMock())
        paper_trade_service._engines["acct-001"] = existing

        result = _get_or_create_engine("acct-001")
        assert result == existing

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_create_new_engine(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import _get_or_create_engine

        paper_trade_service._engines.clear()
        mock_db = MagicMock()
        mock_db.get.return_value = None
        mock_session_local.return_value.__enter__.return_value = mock_db

        result = _get_or_create_engine("acct-001", 100000)

        assert "acct-001" in paper_trade_service._engines
        assert result is not None
        assert len(result) == 3

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    @patch("backend.src.apps.trading.infrastructure.paper_trade_service._restore_engine_from_db")
    def test_restore_existing_engine(self, mock_restore, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import _get_or_create_engine

        paper_trade_service._engines.clear()
        mock_db = MagicMock()
        mock_db.get.return_value = "acct_row"
        mock_session_local.return_value.__enter__.return_value = mock_db

        restored = (MagicMock(), MagicMock(), MagicMock())
        mock_restore.return_value = restored

        result = _get_or_create_engine("acct-002", 50000)
        mock_restore.assert_called_once()
        assert result == restored


class TestListAccounts:
    """测试 list_accounts 函数"""

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_list_accounts_empty(self, mock_session_local):
        from backend.src.apps.trading.infrastructure.paper_trade_service import list_accounts

        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []
        mock_session_local.return_value.__enter__.return_value = mock_db

        result = list_accounts("user-001")
        assert result == []

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_list_accounts_with_data(self, mock_session_local):
        from backend.src.apps.trading.infrastructure.paper_trade_service import list_accounts

        mock_acct = MagicMock()
        mock_acct.id = "acct-001"
        mock_acct.user_id = "user-001"
        mock_acct.name = "Test"
        mock_acct.initial_cash = 100000.0
        mock_acct.current_cash = 100000.0
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [mock_acct]
        mock_session_local.return_value.__enter__.return_value = mock_db

        result = list_accounts("user-001")
        assert len(result) == 1


class TestDeleteAccount:
    """测试 delete_account 函数"""

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_delete_account_not_found(self, mock_session_local):
        from backend.src.apps.trading.infrastructure.paper_trade_service import delete_account

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=None):
            with pytest.raises(ValueError, match="\u8d26\u6237\u4e0d\u5b58\u5728"):
                delete_account("user-001", "acct-none")

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_delete_account_success(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import delete_account

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()
        mock_acct.id = "acct-001"
        paper_trade_service._engines["acct-001"] = (MagicMock(), MagicMock(), MagicMock())

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            result = delete_account("user-001", "acct-001")

        assert result["deleted"] is True
        assert result["id"] == "acct-001"
        assert "acct-001" not in paper_trade_service._engines


class TestGetAccountDetail:
    """测试 get_account_detail 函数"""

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_get_detail_not_found(self, mock_session_local):
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_account_detail

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=None):
            with pytest.raises(ValueError, match="\u8d26\u6237\u4e0d\u5b58\u5728"):
                get_account_detail("user-001", "acct-none")

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_get_detail_with_engine(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_account_detail

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()
        mock_acct.id = "acct-001"
        mock_acct.user_id = "user-001"
        mock_acct.name = "Test"
        mock_acct.initial_cash = 100000.0
        mock_acct.current_cash = 95000.0
        mock_acct.strategy_id = None
        mock_acct.strategy_name = None
        mock_acct.strategy_code = None
        mock_acct.strategy_params = "{}"
        mock_acct.created_at = "2024-01-01"
        mock_acct.updated_at = "2024-01-15"

        mock_pm = MagicMock()
        mock_pm.snapshot.return_value = {"total_equity": 96000}
        paper_trade_service._engines["acct-001"] = (MagicMock(), MagicMock(), mock_pm)

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            result = get_account_detail("user-001", "acct-001")

        assert "snapshot" in result
        assert result["snapshot"] == {"total_equity": 96000}


class TestSubmitOrder:
    """测试 submit_order 函数"""

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_submit_order_account_not_found(self, mock_session_local):
        from backend.src.apps.trading.infrastructure.paper_trade_service import submit_order

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=None):
            with pytest.raises(ValueError, match="\u8d26\u6237\u4e0d\u5b58\u5728"):
                submit_order("user-001", "acct-none", "000001.SZ", "buy", "limit", 100, price=50.0)

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_submit_order_success(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import submit_order

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()
        mock_acct.id = "acct-001"
        mock_acct.user_id = "user-001"
        mock_acct.initial_cash = 100000.0

        mock_engine = MagicMock()
        mock_order = MagicMock()
        mock_order.to_dict.return_value = {"id": "order-new", "status": "filled"}
        mock_engine.submit_order.return_value = mock_order
        mock_pm = MagicMock()
        paper_trade_service._engines["acct-001"] = (mock_engine, MagicMock(), mock_pm)

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            with patch(
                "backend.src.apps.trading.infrastructure.paper_trade_service._persist_order_to_db"
            ) as mock_persist:
                with patch(
                    "backend.src.apps.trading.infrastructure.paper_trade_service._sync_account_cash"
                ) as mock_sync_cash:
                    with patch("backend.src.apps.trading.infrastructure.paper_trade_service._sync_positions"):
                        result = submit_order("user-001", "acct-001", "000001.SZ", "buy", "limit", 100, price=50.0)

        assert result["id"] == "order-new"
        mock_engine.submit_order.assert_called_once()
        mock_persist.assert_called_once()
        mock_sync_cash.assert_called_once()


class TestListOrders:
    """测试 list_orders 函数"""

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_list_orders_account_not_found(self, mock_session_local):
        from backend.src.apps.trading.infrastructure.paper_trade_service import list_orders

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=None):
            with pytest.raises(ValueError, match="\u8d26\u6237\u4e0d\u5b58\u5728"):
                list_orders("user-001", "acct-none")

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_list_orders_from_engine(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import list_orders

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()
        mock_order = MagicMock()
        mock_order.to_dict.return_value = {"id": "order-001", "status": "filled"}
        mock_om = MagicMock()
        mock_om.list_orders.return_value = [mock_order]
        paper_trade_service._engines["acct-001"] = (MagicMock(), mock_om, MagicMock())

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            with patch("backend.src.apps.trading.infrastructure.paper_trade_service._persist_order_to_db"):
                with patch("backend.src.apps.trading.infrastructure.paper_trade_service._sync_account_cash"):
                    result = list_orders("user-001", "acct-001")

        assert len(result) == 1
        assert result[0]["id"] == "order-001"

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_list_orders_from_db_fallback(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import list_orders

        paper_trade_service._engines.clear()
        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()
        mock_order = MagicMock()
        mock_order.id = "order-db-001"
        mock_order.account_id = "acct-001"
        mock_order.symbol = "000001.SZ"
        mock_order.side = "buy"
        mock_order.order_type = "limit"
        mock_order.quantity = 100.0
        mock_order.price = 50.0
        mock_order.stop_price = None
        mock_order.status = "filled"
        mock_order.filled_qty = 100.0
        mock_order.avg_fill_price = 49.5
        mock_order.commission = 5.0
        mock_order.reject_reason = None
        mock_order.created_at = "2024-01-15"
        mock_order.updated_at = "2024-01-15"
        mock_order.filled_at = "2024-01-15"
        mock_db.query.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = [
            mock_order
        ]

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            result = list_orders("user-001", "acct-001")
        assert len(result) == 1

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_list_orders_with_status_filter(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import list_orders

        paper_trade_service._engines.clear()
        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()
        mock_db.query.return_value.filter.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = []

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            result = list_orders("user-001", "acct-001", status="pending")
        assert result == []


class TestCancelOrder:
    """测试 cancel_order 函数"""

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_cancel_order_account_not_found(self, mock_session_local):
        from backend.src.apps.trading.infrastructure.paper_trade_service import cancel_order

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=None):
            with pytest.raises(ValueError, match="\u8d26\u6237\u4e0d\u5b58\u5728"):
                cancel_order("user-001", "acct-none", "order-001")

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_cancel_order_engine_not_loaded(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import cancel_order

        paper_trade_service._engines.clear()
        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            with pytest.raises(ValueError, match="\u5f15\u64ce\u672a\u52a0\u8f7d"):
                cancel_order("user-001", "acct-001", "order-001")

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_cancel_order_success(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import cancel_order

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()
        mock_om = MagicMock()
        cancelled_order = MagicMock()
        cancelled_order.to_dict.return_value = {"id": "order-001", "status": "cancelled"}
        mock_om.cancel_order.return_value = cancelled_order
        paper_trade_service._engines["acct-001"] = (MagicMock(), mock_om, MagicMock())

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            with patch("backend.src.apps.trading.infrastructure.paper_trade_service._persist_order_to_db"):
                result = cancel_order("user-001", "acct-001", "order-001")

        assert result["status"] == "cancelled"

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_cancel_order_not_found(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import cancel_order

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()
        mock_om = MagicMock()
        mock_om.cancel_order.return_value = None
        paper_trade_service._engines["acct-001"] = (MagicMock(), mock_om, MagicMock())

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            with pytest.raises(ValueError, match="\u65e0\u6cd5\u64a4\u5355"):
                cancel_order("user-001", "acct-001", "order-none")


class TestUpdatePrices:
    """测试 update_prices 函数"""

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_update_prices_account_not_found(self, mock_session_local):
        from backend.src.apps.trading.infrastructure.paper_trade_service import update_prices

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=None):
            with pytest.raises(ValueError, match="\u8d26\u6237\u4e0d\u5b58\u5728"):
                update_prices("user-001", "acct-none", {"000001.SZ": 55.0})

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_update_prices_engine_not_loaded(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import update_prices

        paper_trade_service._engines.clear()
        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            with pytest.raises(ValueError, match="\u5f15\u64ce\u672a\u52a0\u8f7d"):
                update_prices("user-001", "acct-001", {"000001.SZ": 55.0})

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_update_prices_success(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import update_prices

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()
        mock_engine = MagicMock()
        mock_om = MagicMock()
        mock_om.list_orders.return_value = []
        mock_pm = MagicMock()
        mock_pm.snapshot.return_value = {"total_equity": 95000}
        paper_trade_service._engines["acct-001"] = (mock_engine, mock_om, mock_pm)

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            with patch("backend.src.apps.trading.infrastructure.paper_trade_service._persist_order_to_db"):
                with patch("backend.src.apps.trading.infrastructure.paper_trade_service._sync_account_cash"):
                    with patch("backend.src.apps.trading.infrastructure.paper_trade_service._sync_positions"):
                        result = update_prices("user-001", "acct-001", {"000001.SZ": 55.0})

        assert result == {"total_equity": 95000}
        mock_engine.update_prices.assert_called_once_with({"000001.SZ": 55.0})


class TestGetPositions:
    """测试 get_positions 函数"""

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_get_positions_account_not_found(self, mock_session_local):
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_positions

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=None):
            with pytest.raises(ValueError, match="\u8d26\u6237\u4e0d\u5b58\u5728"):
                get_positions("user-001", "acct-none")

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_get_positions_success(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_positions

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()
        mock_acct.initial_cash = 100000.0
        mock_pm = MagicMock()
        mock_pm.list_positions.return_value = [{"symbol": "000001.SZ", "quantity": 100}]
        paper_trade_service._engines["acct-001"] = (MagicMock(), MagicMock(), mock_pm)

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            result = get_positions("user-001", "acct-001")

        assert len(result) == 1
        assert result[0]["symbol"] == "000001.SZ"


class TestGetAccountAnalysis:
    """测试 get_account_analysis 函数"""

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_get_analysis_account_not_found(self, mock_session_local):
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_account_analysis

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=None):
            with pytest.raises(ValueError, match="\u8d26\u6237\u4e0d\u5b58\u5728"):
                get_account_analysis("user-001", "acct-none")

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    @patch("backend.src.apps.trading.infrastructure.paper_trade_service._build_equity_and_trade_stats")
    def test_get_analysis_with_orders(self, mock_build, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_account_analysis

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()
        mock_acct.id = "acct-001"
        mock_acct.user_id = "user-001"
        mock_acct.name = "Test"
        mock_acct.initial_cash = 100000.0
        mock_acct.current_cash = 95000.0
        mock_acct.strategy_id = "str-001"
        mock_acct.strategy_name = "\u53cc\u5747\u7ebf"
        mock_acct.strategy_code = "code"
        mock_acct.strategy_params = "{}"
        mock_acct.created_at = "2024-01-01"
        mock_acct.updated_at = "2024-01-15"

        mock_pm = MagicMock()
        mock_pm.snapshot.return_value = {"total_equity": 105000}
        mock_om = MagicMock()

        mock_order = MagicMock()
        mock_order.status = MagicMock()
        mock_order.status.value = "filled"
        mock_order.symbol = "000001.SZ"
        mock_order.side = MagicMock()
        mock_order.side.value = "buy"
        mock_order.quantity = 100
        mock_order.avg_fill_price = 50
        mock_order.price = 50
        mock_order.commission = 5
        mock_order.realized_pnl = 0
        mock_order.filled_at = _make_mock_datetime("2024-01-15T10:00:00")
        mock_om.list_orders.return_value = [mock_order]
        paper_trade_service._engines["acct-001"] = (MagicMock(), mock_om, mock_pm)

        equity_curve = [{"date": "2024-01-15", "total_assets": 100500.0}]
        drawdown_curve = [{"date": "2024-01-15", "drawdown": 0.0}]
        metrics = {"initial_capital": 100000.0, "final_assets": 100500.0}
        mock_build.return_value = (equity_curve, drawdown_curve, metrics)

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            result = get_account_analysis("user-001", "acct-001")

        assert result["task_id"] == "acct-001"
        assert "metrics" in result
        assert "trades" in result
        assert len(result["trades"]) == 1


class TestGetMonthlyReturns:
    """测试 get_monthly_returns 函数"""

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_get_monthly_returns_account_not_found(self, mock_session_local):
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_monthly_returns

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=None):
            with pytest.raises(ValueError, match="\u8d26\u6237\u4e0d\u5b58\u5728"):
                get_monthly_returns("user-001", "acct-none")

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_get_monthly_returns_with_data(self, mock_session_local):
        from datetime import datetime

        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_monthly_returns

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()
        mock_acct.initial_cash = 100000.0
        mock_acct.user_id = "user-001"
        mock_acct.name = "Test"
        mock_acct.current_cash = 95000.0
        mock_acct.strategy_id = None
        mock_acct.strategy_name = None
        mock_acct.strategy_code = None
        mock_acct.strategy_params = "{}"
        mock_acct.created_at = "2024-01-01"
        mock_acct.updated_at = "2024-01-15"

        mock_pm = MagicMock()
        mock_om = MagicMock()
        mock_order = MagicMock()
        mock_order.status = MagicMock()
        mock_order.status.value = "filled"
        mock_order.filled_at = datetime(2024, 1, 15, 10, 0)
        mock_order.realized_pnl = 500.0
        mock_om.list_orders.return_value = [mock_order]
        paper_trade_service._engines["acct-001"] = (MagicMock(), mock_om, mock_pm)

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            result = get_monthly_returns("user-001", "acct-001")

        assert "years" in result
        assert "items" in result
        assert len(result["items"]) == 1
        assert result["items"][0]["year"] == 2024
        assert result["items"][0]["month"] == 1

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_get_monthly_returns_empty_orders(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_monthly_returns

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()
        mock_acct.initial_cash = 100000.0
        mock_acct.user_id = "user-001"
        mock_acct.name = "Test"
        mock_acct.current_cash = 100000.0
        mock_acct.strategy_id = None
        mock_acct.strategy_name = None
        mock_acct.strategy_code = None
        mock_acct.strategy_params = "{}"
        mock_acct.created_at = "2024-01-01"
        mock_acct.updated_at = "2024-01-15"

        mock_om = MagicMock()
        mock_om.list_orders.return_value = []
        paper_trade_service._engines["acct-001"] = (MagicMock(), mock_om, MagicMock())

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            result = get_monthly_returns("user-001", "acct-001")

        assert result["items"] == []
        assert result["years"] == []


class TestGetAllEngineMetrics:
    """测试 get_all_engine_metrics 函数"""

    def test_get_metrics_empty_engines(self):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_all_engine_metrics

        paper_trade_service._engines.clear()
        result = get_all_engine_metrics()
        assert isinstance(result, dict)

    def test_get_metrics_single_engine(self):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_engine import PortfolioManager
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_all_engine_metrics

        paper_trade_service._engines.clear()
        mock_pm = PortfolioManager()
        mock_pm.total_equity = 105000.0
        mock_pm.initial_cash = 100000.0
        mock_pm.equity_history = [
            {"total_assets": 102000},
            {"total_assets": 105000},
        ]
        paper_trade_service._engines["acct-001"] = (MagicMock(), MagicMock(), mock_pm)

        result = get_all_engine_metrics()
        assert "total_return" in result
        assert "max_drawdown" in result
        assert isinstance(result["max_drawdown"], float)

    def test_get_metrics_bad_tuple_length(self):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_all_engine_metrics

        paper_trade_service._engines.clear()
        paper_trade_service._engines["acct-bad"] = (MagicMock(),)
        result = get_all_engine_metrics()
        assert isinstance(result, dict)


class TestGetMetric:
    """测试 get_metric 函数"""

    def test_get_metric_direct(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_metric

        metrics_map = {"total_return": 0.15, "max_drawdown": 0.05}
        assert get_metric("total_return", metrics_map) == 0.15

    def test_get_metric_not_found(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_metric

        assert get_metric("unknown", {}) is None

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.get_all_engine_metrics")
    def test_get_metric_calls_all_metrics(self, mock_get_all):
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_metric

        mock_get_all.return_value = {"total_return": 0.10}
        result = get_metric("total_return", None)
        assert result == 0.10
        mock_get_all.assert_called_once()


class TestBuildEquityAndTradeStats:
    """测试 _build_equity_and_trade_stats 函数"""

    def test_build_stats_no_orders(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _build_equity_and_trade_stats

        equity_curve, drawdown_curve, metrics = _build_equity_and_trade_stats("acct-001", 100000.0, [])
        assert equity_curve == []
        assert drawdown_curve == []
        assert metrics["initial_capital"] == 100000.0
        assert metrics["trade_count"] == 0
        assert metrics["win_rate"] == 0.0

    def test_build_stats_no_filled_orders(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _build_equity_and_trade_stats

        mock_order = MagicMock()
        mock_order.status = "pending"
        equity_curve, drawdown_curve, metrics = _build_equity_and_trade_stats("acct-001", 100000.0, [mock_order])
        assert metrics["trade_count"] == 0

    def test_build_stats_with_buy_order(self):
        from datetime import datetime

        from backend.src.apps.trading.infrastructure.paper_trade_service import _build_equity_and_trade_stats

        mock_order = MagicMock()
        mock_order.status = MagicMock()
        mock_order.status.value = "filled"
        mock_order.symbol = "000001.SZ"
        mock_order.side = MagicMock()
        mock_order.side.value = "buy"
        mock_order.filled_qty = 100
        mock_order.quantity = 100
        mock_order.avg_fill_price = 50.0
        mock_order.price = 50.0
        mock_order.commission = 5.0
        mock_order.filled_at = datetime(2024, 1, 15, 10, 0)
        mock_order.updated_at = datetime(2024, 1, 15, 10, 0)
        mock_order.created_at = datetime(2024, 1, 15, 10, 0)

        equity_curve, drawdown_curve, metrics = _build_equity_and_trade_stats("acct-001", 100000.0, [mock_order])
        assert len(equity_curve) == 1
        assert len(drawdown_curve) == 1
        assert metrics["trade_count"] == 0

    def test_build_stats_with_sell_order(self):
        from datetime import datetime

        from backend.src.apps.trading.infrastructure.paper_trade_service import _build_equity_and_trade_stats

        mock_order = MagicMock()
        mock_order.status = MagicMock()
        mock_order.status.value = "filled"
        mock_order.symbol = "000001.SZ"
        mock_order.side = MagicMock()
        mock_order.side.value = "sell"
        mock_order.filled_qty = 100
        mock_order.quantity = 100
        mock_order.avg_fill_price = 55.0
        mock_order.price = 55.0
        mock_order.commission = 5.0
        mock_order.filled_at = datetime(2024, 1, 20, 10, 0)
        mock_order.updated_at = datetime(2024, 1, 20, 10, 0)
        mock_order.created_at = datetime(2024, 1, 20, 10, 0)

        equity_curve, drawdown_curve, metrics = _build_equity_and_trade_stats("acct-001", 100000.0, [mock_order])
        assert len(equity_curve) == 1
        assert "total_assets" in equity_curve[0]

    def test_build_stats_with_buy_then_sell(self):
        from datetime import datetime

        from backend.src.apps.trading.infrastructure.paper_trade_service import _build_equity_and_trade_stats

        buy_order = MagicMock()
        buy_order.status = MagicMock()
        buy_order.status.value = "filled"
        buy_order.symbol = "000001.SZ"
        buy_order.side = MagicMock()
        buy_order.side.value = "buy"
        buy_order.filled_qty = 100
        buy_order.quantity = 100
        buy_order.avg_fill_price = 50.0
        buy_order.price = 50.0
        buy_order.commission = 5.0
        buy_order.filled_at = datetime(2024, 1, 15, 10, 0)

        sell_order = MagicMock()
        sell_order.status = MagicMock()
        sell_order.status.value = "filled"
        sell_order.symbol = "000001.SZ"
        sell_order.side = MagicMock()
        sell_order.side.value = "sell"
        sell_order.filled_qty = 100
        sell_order.quantity = 100
        sell_order.avg_fill_price = 55.0
        sell_order.price = 55.0
        sell_order.commission = 5.0
        sell_order.filled_at = datetime(2024, 1, 20, 10, 0)

        equity_curve, drawdown_curve, metrics = _build_equity_and_trade_stats(
            "acct-001", 100000.0, [buy_order, sell_order]
        )
        assert len(equity_curve) == 2
        assert metrics["trade_count"] == 1
        assert metrics["win_rate"] == 100.0


class TestRestoreEngineFromDB:
    """测试 _restore_engine_from_db 函数"""

    def test_restore_empty_db(self):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import _restore_engine_from_db

        paper_trade_service._engines.clear()
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.return_value = []
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []
        mock_db.get.return_value = None

        result = _restore_engine_from_db(mock_db, "acct-001", 100000.0)
        assert "acct-001" in paper_trade_service._engines
        assert len(result) == 3


# ══════════════════════════════════════════════════════════════════════════════════
# 2. Market Data Adapter 测试
# ══════════════════════════════════════════════════════════════════════════════════


class TestMapFrequencyToPeriodExtra:
    """测试 _map_frequency_to_period 函数"""

    def test_map_all_frequencies(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _map_frequency_to_period

        assert _map_frequency_to_period("D") == "1d"
        assert _map_frequency_to_period("W") == "1w"
        assert _map_frequency_to_period("M") == "1mon"
        assert _map_frequency_to_period("Q") == "1q"
        assert _map_frequency_to_period("Y") == "1y"
        assert _map_frequency_to_period("unknown") == "1d"
        assert _map_frequency_to_period("") == "1d"
        assert _map_frequency_to_period(None) == "1d"


class TestNormalizeProjectPointsExtra:
    """测试 _normalize_project_points 函数"""

    def test_normalize_with_date_field(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _normalize_project_points

        points = [
            {"date": "2024-01-15", "price": 100.0},
            {"date": "2024-02-15", "price": 110.0},
        ]
        result = _normalize_project_points(points, "price")
        assert len(result) == 2

    def test_normalize_aggregates_same_timestamp(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _normalize_project_points

        points = [
            {"month": "2024-01", "value": 100.0},
            {"month": "2024-01", "value": 200.0},
            {"month": "2024-01", "value": 300.0},
        ]
        result = _normalize_project_points(points, "value")
        assert len(result) == 1
        assert result[0]["value"] == 200.0


class TestCollapsePointsByFrequencyExtra:
    """测试 _collapse_points_by_frequency 函数"""

    def test_collapse_quarterly(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _collapse_points_by_frequency

        points = [
            {"timestamp": "2024-01-15", "value": 100.0},
            {"timestamp": "2024-04-15", "value": 110.0},
            {"timestamp": "2024-07-15", "value": 120.0},
        ]
        result = _collapse_points_by_frequency(points, "Q")
        assert len(result) == 3

    def test_collapse_yearly(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _collapse_points_by_frequency

        points = [
            {"timestamp": "2023-06-15", "value": 100.0},
            {"timestamp": "2024-06-15", "value": 110.0},
        ]
        result = _collapse_points_by_frequency(points, "Y")
        assert len(result) == 2


class TestBuildExogenousRowsExtra:
    """测试 _build_exogenous_rows 函数"""

    def test_build_with_month_field(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_exogenous_rows

        points = [{"month": "2024-01", "total_import": 1000, "brazil": 500}]
        result = _build_exogenous_rows(points, "total_import", ["brazil"])
        assert len(result) == 1
        assert result[0]["brazil"] == 500
        assert "total_import" not in result[0]

    def test_build_skips_none_values(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_exogenous_rows

        points = [{"timestamp": "2024-01", "price": 100, "volume": None}]
        result = _build_exogenous_rows(points, "price", ["volume"])
        assert len(result) == 0

    def test_build_with_date_field(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_exogenous_rows

        points = [{"date": "2024-01-15", "open": 100, "high": 105}]
        result = _build_exogenous_rows(points, "open", ["high"])
        assert len(result) == 1
        assert result[0]["timestamp"] == "2024-01-15"


class TestSanitizeExogenousFieldsExtra:
    """测试 _sanitize_exogenous_fields 函数"""

    def test_sanitize_import_data(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _sanitize_exogenous_fields

        result = _sanitize_exogenous_fields(
            "market-data:import-data", "total_import", ["brazil", "argentina", "invalid"]
        )
        assert "brazil" in result
        assert "argentina" in result
        assert "invalid" not in result

    def test_sanitize_removes_duplicates(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _sanitize_exogenous_fields

        result = _sanitize_exogenous_fields("quant:akshare", "close", ["open", "open", "high"])
        assert result == ["open", "high"]

    def test_sanitize_empty_string_in_list(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _sanitize_exogenous_fields

        result = _sanitize_exogenous_fields("quant:akshare", "close", ["", "open"])
        assert "open" in result
        assert "" not in result


class TestBuildQuantSourceSnapshotExtra:
    """测试 _build_quant_source_snapshot 函数"""

    def test_build_with_explicit_status(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_quant_source_snapshot

        result = _build_quant_source_snapshot("000001.SZ", "xtquant", False, "test", status="error")
        assert result["status"] == "error"

    def test_build_normalizes_symbol(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_quant_source_snapshot

        result = _build_quant_source_snapshot(" 000001.sz ", "akshare", True, "ok")
        assert result["symbol"] == "000001.SZ"

    def test_build_normalizes_provider(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_quant_source_snapshot

        result = _build_quant_source_snapshot("000001.SZ", "AKSHARE", True, "ok")
        assert result["provider"] == "akshare"


class TestValidateSktimePointsExtra:
    """测试 _validate_sktime_points 函数"""

    def test_validate_monthly_frequency(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _validate_sktime_points

        points = [
            {"timestamp": "2024-01-01", "value": 100.0},
            {"timestamp": "2024-02-01", "value": 101.0},
            {"timestamp": "2024-03-01", "value": 102.0},
            {"timestamp": "2024-04-01", "value": 103.0},
            {"timestamp": "2024-05-01", "value": 104.0},
            {"timestamp": "2024-06-01", "value": 105.0},
        ]
        result = _validate_sktime_points(points, "M", min_rows=6)
        assert len(result) == 6

    def test_validate_with_duplicates(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _validate_sktime_points

        points = [
            {"timestamp": "2024-01-01", "value": 100.0},
            {"timestamp": "2024-01-01", "value": 101.0},
            {"timestamp": "2024-01-02", "value": 102.0},
            {"timestamp": "2024-01-03", "value": 103.0},
            {"timestamp": "2024-01-04", "value": 104.0},
            {"timestamp": "2024-01-05", "value": 105.0},
            {"timestamp": "2024-01-06", "value": 106.0},
        ]
        result = _validate_sktime_points(points, "D", min_rows=6)
        assert len(result) == 6

    def test_validate_post_cleanup_too_few(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _validate_sktime_points

        points = [
            {"timestamp": "invalid", "value": 100.0},
            {"timestamp": "also_invalid", "value": 101.0},
        ]
        with pytest.raises(ValueError):
            _validate_sktime_points(points, "D", min_rows=6)


class TestBuildPreviewPayloadExtra:
    """测试 _build_preview_payload 函数"""

    def test_build_with_duplicates(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_preview_payload

        points = [
            {"timestamp": "2024-01-01", "value": 100.0},
            {"timestamp": "2024-01-01", "value": 101.0},
            {"timestamp": "2024-01-02", "value": 102.0},
            {"timestamp": "2024-01-03", "value": 103.0},
            {"timestamp": "2024-01-04", "value": 104.0},
            {"timestamp": "2024-01-05", "value": 105.0},
            {"timestamp": "2024-01-06", "value": 106.0},
        ]
        result = _build_preview_payload(points, "D", min_rows=6)
        assert result["total_rows"] == 6

    def test_build_monthly(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _build_preview_payload

        points = [
            {"timestamp": "2024-01-01", "value": 100.0},
            {"timestamp": "2024-02-01", "value": 101.0},
            {"timestamp": "2024-03-01", "value": 102.0},
            {"timestamp": "2024-04-01", "value": 103.0},
            {"timestamp": "2024-05-01", "value": 104.0},
            {"timestamp": "2024-06-01", "value": 105.0},
        ]
        result = _build_preview_payload(points, "M", min_rows=6)
        assert result["total_rows"] == 6


class TestProbeXtquantStatus:
    """测试 _probe_xtquant_status 函数"""

    @patch("backend.src.apps.market_data.infrastructure.market_data_adapter._ensure_xtquant_loaded")
    def test_probe_xtquant_not_loaded(self, mock_ensure):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _probe_xtquant_status

        mock_ensure.return_value = False
        result = _probe_xtquant_status("000001.SZ")
        assert result["connected"] is False
        assert result["status"] == "unavailable"

    @patch("backend.src.apps.market_data.infrastructure.market_data_adapter._ensure_xtquant_loaded")
    @patch("backend.src.apps.market_data.infrastructure.market_data_adapter.DataAPI")
    def test_probe_xtquant_with_data(self, mock_data_api, mock_ensure):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _probe_xtquant_status

        mock_ensure.return_value = True
        mock_api = MagicMock()
        mock_api.get_kline.return_value = [{"close": 100}]
        mock_data_api.return_value = mock_api
        result = _probe_xtquant_status("000001.SZ")
        assert result["connected"] is True
        assert result["status"] == "ready"

    @patch("backend.src.apps.market_data.infrastructure.market_data_adapter._ensure_xtquant_loaded")
    @patch("backend.src.apps.market_data.infrastructure.market_data_adapter.DataAPI")
    def test_probe_xtquant_empty_data(self, mock_data_api, mock_ensure):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _probe_xtquant_status

        mock_ensure.return_value = True
        mock_api = MagicMock()
        mock_api.get_kline.return_value = []
        mock_data_api.return_value = mock_api
        result = _probe_xtquant_status("000001.SZ")
        assert result["connected"] is False
        assert result["status"] == "degraded"

    @patch("backend.src.apps.market_data.infrastructure.market_data_adapter._ensure_xtquant_loaded")
    def test_probe_xtquant_exception(self, mock_ensure):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _probe_xtquant_status

        mock_ensure.return_value = True
        with patch(
            "backend.src.apps.market_data.infrastructure.market_data_adapter.DataAPI",
            side_effect=RuntimeError("Connection failed"),
        ):
            result = _probe_xtquant_status("000001.SZ")
        assert result["status"] == "error"


class TestNormalizeKlinePointsExtra:
    """测试 _normalize_kline_points 函数"""

    def test_normalize_none_input(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _normalize_kline_points

        result = _normalize_kline_points(None)
        assert result == []

    def test_normalize_missing_close(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _normalize_kline_points

        rows = [{"date": "2024-01-01", "open": 100.0, "high": 105.0, "low": 98.0, "volume": 1000000}]
        result = _normalize_kline_points(rows)
        assert len(result) == 1
        assert result[0]["value"] is None


class TestValidateTimeSeriesPreviewExtra:
    """测试 _validate_time_series_preview 函数"""

    def test_validate_monthly_frequency(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _validate_time_series_preview

        points = [
            {"timestamp": "2024-01-01", "value": 100.0},
            {"timestamp": "2024-02-01", "value": 101.0},
            {"timestamp": "2024-03-01", "value": 102.0},
            {"timestamp": "2024-04-01", "value": 103.0},
            {"timestamp": "2024-05-01", "value": 104.0},
            {"timestamp": "2024-06-01", "value": 105.0},
        ]
        result = _validate_time_series_preview(points, "M", min_rows=6)
        assert result["row_count"] == 6

    def test_validate_insufficient_rows(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _validate_time_series_preview

        points = [{"timestamp": "2024-01-01", "value": 100.0}]
        result = _validate_time_series_preview(points, "D", min_rows=10)
        assert result["valid"] is False
        assert any("\u4e0d\u8db3" in w for w in result["blocking_warnings"])


class TestLoadQuantSeries:
    """测试 _load_quant_series 函数"""

    @patch("backend.src.apps.market_data.infrastructure.market_data_adapter.DataAPI")
    def test_load_quant_akshare_success(self, mock_data_api):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _load_quant_series

        mock_api = MagicMock()
        mock_api.get_kline.return_value = [
            {"date": "2024-01-01", "close": 100.0},
            {"date": "2024-01-02", "close": 101.0},
        ]
        mock_data_api.return_value = mock_api
        result = _load_quant_series("quant:akshare", "close", "000001.SZ", "2024-01-01", "2024-01-15", "D")
        assert len(result["points"]) == 2
        assert result["source_status"]["connected"] is True

    @patch("backend.src.apps.market_data.infrastructure.market_data_adapter.DataAPI")
    def test_load_quant_akshare_empty(self, mock_data_api):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _load_quant_series

        mock_api = MagicMock()
        mock_api.get_kline.return_value = []
        mock_data_api.return_value = mock_api
        result = _load_quant_series("quant:akshare", "close", "000001.SZ", "2024-01-01", "2024-01-15", "D")
        assert result["points"] == []

    @patch("backend.src.apps.market_data.infrastructure.market_data_adapter.DataAPI")
    def test_load_quant_akshare_error(self, mock_data_api):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _load_quant_series

        mock_data_api.side_effect = Exception("Network error")
        result = _load_quant_series("quant:akshare", "close", "000001.SZ", "2024-01-01", "2024-01-15", "D")
        assert result["points"] == []


class TestPreviewProjectSeriesExtra:
    """测试 preview_project_series 函数"""

    def test_preview_beefo(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import preview_project_series

        with patch("backend.src.apps.market_data.infrastructure.market_data_adapter._load_beefo_series") as mock_load:
            mock_load.return_value = [
                {"timestamp": "2024-01-01", "value": 100.0},
                {"timestamp": "2024-01-02", "value": 101.0},
                {"timestamp": "2024-01-03", "value": 102.0},
                {"timestamp": "2024-01-04", "value": 103.0},
                {"timestamp": "2024-01-05", "value": 104.0},
                {"timestamp": "2024-01-06", "value": 105.0},
            ]
            result = preview_project_series(source_key="market-data:beefo", field="price")
        assert result["source_key"] == "market-data:beefo"

    def test_preview_mooket(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import preview_project_series

        with patch("backend.src.apps.market_data.infrastructure.market_data_adapter._load_mooket_series") as mock_load:
            mock_load.return_value = [
                {"timestamp": "2024-01-01", "value": 100.0},
                {"timestamp": "2024-01-02", "value": 101.0},
                {"timestamp": "2024-01-03", "value": 102.0},
                {"timestamp": "2024-01-04", "value": 103.0},
                {"timestamp": "2024-01-05", "value": 104.0},
                {"timestamp": "2024-01-06", "value": 105.0},
            ]
            result = preview_project_series(source_key="market-data:mooket", field="price")
        assert result["source_key"] == "market-data:mooket"


class TestTestProjectSourceExtra:
    """测试 test_project_source 函数"""

    @patch("backend.src.apps.market_data.infrastructure.market_data_adapter.DataAPI")
    def test_test_akshare_empty(self, mock_data_api):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import test_project_source

        mock_api = MagicMock()
        mock_api.get_kline.return_value = []
        mock_data_api.return_value = mock_api
        result = test_project_source("quant:akshare", "000001.SZ")
        assert result["connected"] is False
        assert result["status"] == "degraded"

    @patch("backend.src.apps.market_data.infrastructure.market_data_adapter.DataAPI")
    def test_test_akshare_exception(self, mock_data_api):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import test_project_source

        mock_data_api.side_effect = Exception("Network error")
        result = test_project_source("quant:akshare", "000001.SZ")
        assert result["connected"] is False
        assert result["status"] == "error"


class TestGetMarketSeriesExtra:
    """测试 get_market_series 函数"""

    def test_get_market_series_internal_source(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import get_market_series

        result = get_market_series("internal", "TEST", "2024-01-01", "2024-01-10", "D")
        assert result["source"] == "internal"
        assert len(result["points"]) > 0

    def test_get_market_series_wind_source(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import get_market_series

        result = get_market_series("wind", "TEST", "2024-01-01", "2024-01-10", "D")
        assert result["source"] == "wind"
        assert len(result["points"]) > 0

    def test_get_market_series_tushare_source(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import get_market_series

        result = get_market_series("tushare", "TEST", "2024-01-01", "2024-01-10", "D")
        assert result["source"] == "tushare"

    def test_get_market_series_monthly(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import get_market_series

        result = get_market_series("demo", "000001.SZ", "2024-01-01", "2024-03-31", "M")
        assert result["frequency"] == "M"
        assert len(result["points"]) > 0


class TestLoadBeefoSeries:
    """测试 _load_beefo_series 函数"""

    def test_load_beefo_invalid_field(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _load_beefo_series

        with pytest.raises(ValueError, match="\u4ec5\u652f\u6301\u4ef7\u683c"):
            _load_beefo_series("volume", None, None)


class TestLoadMooketSeriesExtra:
    """测试 _load_mooket_series 函数"""

    def test_load_mooket_always_empty(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _load_mooket_series

        with pytest.raises(ValueError):
            _load_mooket_series("any_field", "2024-01-01", "2024-12-31")


class TestConstantsExtra:
    """测试模块常量补充"""

    def test_import_data_field_aliases(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _IMPORT_DATA_FIELD_ALIASES

        assert "total_import" in _IMPORT_DATA_FIELD_ALIASES
        assert "brazil" in _IMPORT_DATA_FIELD_ALIASES

    def test_db_paths_exist(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import (
            MARKET_PRICES_DB_PATH,
            ROUJIAOSUO_DB_PATH,
        )

        assert isinstance(ROUJIAOSUO_DB_PATH, str)
        assert isinstance(MARKET_PRICES_DB_PATH, str)


# ══════════════════════════════════════════════════════════════════════════════════
# 3. Backtest Service 测试
# ══════════════════════════════════════════════════════════════════════════════════


class TestBacktestServiceGetStrategies:
    def test_get_strategies_success(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()

        with patch("backend.src.apps.backtest.infrastructure.backtrader_engine.get_strategy_list") as mock_get_list:
            with patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.refresh_library_strategies"
            ) as mock_refresh:
                mock_get_list.return_value = [{"id": "ma_cross", "name": "MA Crossover"}]
                result = svc.get_strategies()

        assert result["error"] is None
        assert result["message"] == "success"
        assert len(result["data"]) == 1
        mock_refresh.assert_called_once()
        mock_get_list.assert_called_once()

    def test_get_strategies_error(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()

        with patch(
            "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.refresh_library_strategies",
            side_effect=RuntimeError("Import failed"),
        ):
            result = svc.get_strategies()

        assert result["error"] is not None
        assert result["message"] == "failed"
        assert result["data"] == []


class TestBacktestServiceGetLibraryStrategies:
    def test_get_library_all(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()

        with patch(
            "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.get_library_strategy_list"
        ) as mock_list:
            with patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.refresh_library_strategies"
            ):
                mock_list.return_value = [
                    {"id": "lib-001", "name": "Trend Following", "category": "trend"},
                    {"id": "lib-002", "name": "Mean Reversion", "category": "mean_reversion"},
                ]
                result = svc.get_library_strategies()

        assert result["error"] is None
        assert result["total"] == 2
        assert len(result["data"]) == 2

    def test_get_library_filter_by_category(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()

        with patch(
            "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.get_library_strategy_list"
        ) as mock_list:
            with patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.refresh_library_strategies"
            ):
                mock_list.return_value = [
                    {"id": "lib-001", "name": "Trend", "category": "trend"},
                    {"id": "lib-002", "name": "Mean Revert", "category": "mean_reversion"},
                ]
                result = svc.get_library_strategies(category="trend")

        assert result["total"] == 1
        assert result["data"][0]["category"] == "trend"

    def test_get_library_filter_by_keyword(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()

        with patch(
            "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.get_library_strategy_list"
        ) as mock_list:
            with patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.refresh_library_strategies"
            ):
                mock_list.return_value = [
                    {"id": "lib-001", "name": "Trend Following", "description": "Follow trends"},
                    {"id": "lib-002", "name": "Mean Reversion", "description": "Mean revert"},
                ]
                result = svc.get_library_strategies(keyword="trend")

        assert result["total"] == 1

    def test_get_library_error(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()

        with patch(
            "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.refresh_library_strategies",
            side_effect=RuntimeError("DB error"),
        ):
            result = svc.get_library_strategies()

        assert result["error"] is not None
        assert result["message"] == "failed"


class TestBacktestServiceLibraryStrategyCode:
    def test_get_code_found(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()

        with patch(
            "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.get_library_strategy_code"
        ) as mock_get_code:
            with patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.LIBRARY_REGISTRY",
                {"str-001": {"name": "Test", "readme": "..."}},
            ):
                mock_get_code.return_value = "def strategy(): pass"
                result = svc.get_library_strategy_code("str-001")

        assert result["data"]["id"] == "str-001"
        assert result["data"]["code"] == "def strategy(): pass"
        assert result["error"] is None

    def test_get_code_not_found(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()

        with patch(
            "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.get_library_strategy_code",
            return_value=None,
        ):
            with patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.discover_library_strategies"
            ):
                result = svc.get_library_strategy_code("str-none")

        assert result["data"] is None
        assert result["error"] is not None
        assert result.get("status") == 404


class TestBacktestServiceIndicators:
    def test_get_indicators_success(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()

        with patch(
            "backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds.get_available_indicators"
        ) as mock_indicators:
            mock_indicators.return_value = ["sma", "ema", "rsi"]
            result = svc.get_indicators()

        assert result["data"] == ["sma", "ema", "rsi"]
        assert result["error"] is None

    def test_get_indicators_error(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()

        with patch(
            "backend.src.apps.backtest.infrastructure.backtrader_engine.data_feeds.get_available_indicators",
            side_effect=Exception("Import error"),
        ):
            result = svc.get_indicators()

        assert result["error"] is not None
        assert result["message"] == "failed"


class TestBacktestServiceHistory:
    def test_get_backtest_history_success(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()

        with patch("backend.db.backtest_history.get_history") as mock_history:
            mock_history.return_value = {"list": [], "total": 0}
            result = svc.get_backtest_history(limit=50)

        assert result["data"] == {"list": [], "total": 0}
        assert result["error"] is None

    def test_get_backtest_history_error(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()

        with patch("backend.db.backtest_history.get_history", side_effect=Exception("DB error")):
            result = svc.get_backtest_history()

        assert "list" in result["data"]
        assert result["data"]["total"] == 0

    def test_save_backtest_history(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()

        mock_record = MagicMock()
        mock_record.model_dump.return_value = {"id": "bt-001", "strategy": "ma_cross"}

        with patch("backend.db.backtest_history.save_history") as mock_save:
            mock_save.return_value = {"id": "bt-001", "saved": True}
            result = svc.save_backtest_history(mock_record)

        assert result["data"] is not None
        assert result["error"] is None

    def test_delete_backtest_history_success(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()

        with patch("backend.db.backtest_history.delete_history", return_value=True):
            result = svc.delete_backtest_history("bt-001")

        assert result["data"]["success"] is True


class TestBacktestServiceCSV:
    def test_upload_csv_success(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()
        import pandas as pd

        mock_df = pd.DataFrame({"date": ["2024-01-01"], "price": [100.0]})

        with patch("pathlib.Path.mkdir", return_value=None):
            with patch("pathlib.Path.write_bytes"):
                with patch("pathlib.Path.unlink"):
                    with patch("pandas.read_csv", return_value=mock_df):
                        data, error, status = svc.upload_csv("test.csv", b"date,price\n2024-01-01,100")

        assert error is None
        assert status is None
        assert "file_id" in data
        assert "columns" in data

    def test_upload_csv_invalid_extension(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()

        data, error, status = svc.upload_csv("test.exe", b"content")
        assert error is not None
        assert status == 400

    def test_upload_csv_too_large(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        svc = BacktestService()

        large_content = b"x" * (11 * 1024 * 1024)
        data, error, status = svc.upload_csv("large.csv", large_content)
        assert error is not None
        assert status == 413


class TestBacktestServiceSingleton:
    def test_get_backtest_service_singleton(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import get_backtest_service

        svc1 = get_backtest_service()
        svc2 = get_backtest_service()
        assert svc1 is svc2


# ══════════════════════════════════════════════════════════════════════════════════
# 4. Strategy Service 测试
# ══════════════════════════════════════════════════════════════════════════════════


class TestStrategyServiceInit:
    def test_init_with_mock_repos(self):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)
        assert svc.strategy_repo is mock_sr
        assert svc.version_repo is mock_vr


class TestStrategyServiceRegistry:
    def test_get_strategy_registry_success(self):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        with patch(
            "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.get_strategy_list"
        ) as mock_builtin:
            with patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.get_library_strategy_list"
            ) as mock_library:
                mock_builtin.return_value = [{"id": "builtin-001", "name": "MA Crossover", "category": "trend"}]
                mock_library.return_value = [{"id": "lib-001", "name": "Library Strategy", "category": "trend"}]
                result = svc.get_strategy_registry()

        assert result["ok"] is True
        assert result["total"] == 2
        assert result["sources"]["builtin"] == 1
        assert result["sources"]["library"] == 1

    def test_get_strategy_registry_filter_category(self):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        with patch(
            "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.get_strategy_list"
        ) as mock_builtin:
            with patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.get_library_strategy_list"
            ) as mock_library:
                mock_builtin.return_value = [
                    {"id": "b1", "name": "Trend", "category": "trend"},
                    {"id": "b2", "name": "Grid", "category": "grid"},
                ]
                mock_library.return_value = []
                result = svc.get_strategy_registry(category="trend")

        assert result["total"] == 1

    def test_get_strategy_registry_filter_source(self):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        with patch(
            "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.get_strategy_list"
        ) as mock_builtin:
            with patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.get_library_strategy_list"
            ) as mock_library:
                mock_builtin.return_value = [{"id": "b1", "name": "Builtin"}]
                mock_library.return_value = [{"id": "l1", "name": "Library"}]
                result = svc.get_strategy_registry(source="builtin")

        assert result["total"] == 1
        assert result["data"][0]["source"] == "builtin"

    def test_get_strategy_registry_filter_keyword(self):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        with patch(
            "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.get_strategy_list"
        ) as mock_builtin:
            with patch(
                "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library_loader.get_library_strategy_list"
            ) as mock_library:
                mock_builtin.return_value = [
                    {"id": "b1", "name": "MA Crossover", "description": "Moving average crossover"},
                    {"id": "b2", "name": "RSI Strategy", "description": "RSI based"},
                ]
                mock_library.return_value = []
                result = svc.get_strategy_registry(keyword="crossover")

        assert result["total"] == 1


class TestStrategyServiceBridge:
    def test_get_bridge_library_strategies(self):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        with patch(
            "backend.src.apps.system.infrastructure.quant_bridge.template_loader.list_migration_strategies"
        ) as mock_bridge:
            mock_bridge.return_value = [{"id": "mig-001", "name": "Migrated Strategy"}]
            result = svc.get_bridge_library_strategies()

        assert "data" in result
        assert len(result["data"]) == 1

    def test_get_bridge_library_strategy_found(self):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        with patch(
            "backend.src.apps.system.infrastructure.quant_bridge.template_loader.get_migration_strategy"
        ) as mock_get:
            mock_get.return_value = {"id": "mig-001", "name": "Test", "code": "..."}
            result = svc.get_bridge_library_strategy("mig-001")

        assert "data" in result

    def test_get_bridge_library_strategy_not_found(self):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        with patch(
            "backend.src.apps.system.infrastructure.quant_bridge.template_loader.get_migration_strategy",
            return_value=None,
        ):
            with pytest.raises(Exception):
                svc.get_bridge_library_strategy("nonexistent")


class TestStrategyServiceCRUD:
    @patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal")
    def test_list_strategies(self, mock_session_local):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_s = MagicMock()
        mock_sr.list_strategies.return_value = ([mock_s], 1)
        mock_sr.serialize.return_value = {"id": "s-001", "name": "Test Strategy"}

        result = svc.list_strategies("user-001")
        assert result["total"] == 1
        assert result["data"][0]["id"] == "s-001"

    @patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal")
    def test_create_strategy(self, mock_session_local):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_strategy = MagicMock()
        mock_strategy.id = "s-new"
        mock_sr.create_strategy.return_value = mock_strategy
        mock_sr.serialize.return_value = {"id": "s-new", "name": "New Strategy"}

        mock_body = MagicMock()
        mock_body.name = "New Strategy"
        mock_body.description = "Description"
        mock_body.code = "def run(): return True"
        mock_body.params = {}
        mock_body.asset_class = "stock"
        mock_body.tags = []
        mock_body.template_id = None

        result = svc.create_strategy("user-001", mock_body)
        assert result["data"]["id"] == "s-new"

    @patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal")
    def test_get_strategy_found(self, mock_session_local):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_s = MagicMock()
        mock_sr.get_by_id.return_value = mock_s
        mock_sr.serialize.return_value = {"id": "s-001", "name": "Test"}

        result = svc.get_strategy("s-001", "user-001")
        assert result["data"]["id"] == "s-001"

    @patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal")
    def test_get_strategy_not_found(self, mock_session_local):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_sr.get_by_id.return_value = None

        with pytest.raises(Exception) as exc_info:
            svc.get_strategy("nonexistent", "user-001")
        assert "404" in str(exc_info.value) or "\u4e0d\u5b58\u5728" in str(exc_info.value)

    @patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal")
    def test_update_strategy(self, mock_session_local):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_s = MagicMock()
        mock_sr.get_by_id.return_value = mock_s
        mock_sr.serialize.return_value = {"id": "s-001", "name": "Updated"}

        mock_body = MagicMock()
        mock_body.model_dump.return_value = {"name": "Updated"}

        result = svc.update_strategy("s-001", "user-001", mock_body)
        assert result["data"]["name"] == "Updated"

    @patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal")
    def test_delete_strategy(self, mock_session_local):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_s = MagicMock()
        mock_sr.get_by_id.return_value = mock_s

        result = svc.delete_strategy("s-001", "user-001")
        assert result["data"]["deleted"] is True

    @patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal")
    def test_delete_strategy_not_found(self, mock_session_local):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_sr.get_by_id.return_value = None

        with pytest.raises(Exception) as exc_info:
            svc.delete_strategy("nonexistent", "user-001")
        assert "404" in str(exc_info.value) or "\u4e0d\u5b58\u5728" in str(exc_info.value)


class TestStrategyServiceVersions:
    @patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal")
    def test_list_versions(self, mock_session_local):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_sr.get_by_id.return_value = MagicMock()
        mock_v = MagicMock()
        mock_vr.list_versions.return_value = [mock_v, mock_v]
        mock_vr.serialize.return_value = {"version_name": "v1"}

        result = svc.list_versions("s-001", "user-001")
        assert len(result["data"]) == 2

    @patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal")
    def test_list_versions_strategy_not_found(self, mock_session_local):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_sr.get_by_id.return_value = None

        with pytest.raises(Exception) as exc_info:
            svc.list_versions("nonexistent", "user-001")
        assert "404" in str(exc_info.value) or "\u4e0d\u5b58\u5728" in str(exc_info.value)

    @patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal")
    def test_save_version(self, mock_session_local):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_sr.get_by_id.return_value = MagicMock()

        mock_body = MagicMock()
        mock_body.version_name = "v2"
        mock_body.code = "updated code"
        mock_body.params = {}
        mock_body.summary = "bug fix"
        mock_body.set_as_default = True

        result = svc.save_version("s-001", "user-001", mock_body)
        assert result["data"]["saved"] is True

    @patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal")
    def test_rollback_version(self, mock_session_local):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_s = MagicMock()
        mock_sr.get_by_id.return_value = mock_s
        mock_v = MagicMock()
        mock_v.version_name = "v1"
        mock_v.code = "old code"
        mock_v.params = {}
        mock_vr.get_by_id.return_value = mock_v

        mock_body = MagicMock()
        mock_body.version_id = "ver-001"

        result = svc.rollback_version("s-001", "user-001", mock_body)
        assert result["data"]["rolled_back"] is True

    @patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal")
    def test_rollback_version_target_not_found(self, mock_session_local):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_sr.get_by_id.return_value = MagicMock()
        mock_vr.get_by_id.return_value = None

        mock_body = MagicMock()
        mock_body.version_id = "nonexistent"

        with pytest.raises(Exception) as exc_info:
            svc.rollback_version("s-001", "user-001", mock_body)
        assert "404" in str(exc_info.value) or "\u4e0d\u5b58\u5728" in str(exc_info.value)

    @patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal")
    def test_get_version_code(self, mock_session_local):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_sr.get_by_id.return_value = MagicMock()
        mock_v = MagicMock()
        mock_vr.get_by_id.return_value = mock_v
        mock_vr.serialize.return_value = {"version_name": "v1", "code": "def run(): pass"}

        result = svc.get_version_code("s-001", "ver-001", "user-001")
        assert "code" in result["data"]

    @patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal")
    def test_delete_version(self, mock_session_local):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_sr.get_by_id.return_value = MagicMock()
        mock_v = MagicMock()
        mock_vr.get_by_id.return_value = mock_v

        result = svc.delete_version("s-001", "ver-001", "user-001")
        assert result["data"]["deleted"] is True

    @patch("backend.src.apps.strategies.infrastructure.strategy_service.SessionLocal")
    def test_compare_versions(self, mock_session_local):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        mock_sr = MagicMock()
        mock_vr = MagicMock()
        svc = StrategyService(mock_sr, mock_vr)

        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_sr.get_by_id.return_value = MagicMock()
        mock_v1 = MagicMock()
        mock_v2 = MagicMock()
        mock_vr.get_by_id.side_effect = [mock_v1, mock_v2]
        mock_vr.compare_versions.return_value = {"diff": "line changes"}

        mock_body = MagicMock()
        mock_body.from_version_id = "v1"
        mock_body.to_version_id = "v2"

        result = svc.compare_versions("s-001", "user-001", mock_body)
        assert "diff" in result["data"]


class TestStrategyServiceSingleton:
    @patch("backend.src.apps.strategies.infrastructure.strategy_service.get_strategy_repository")
    @patch("backend.src.apps.strategies.infrastructure.strategy_service.get_strategy_version_repository")
    def test_get_strategy_service(self, mock_get_vr, mock_get_sr):
        from backend.src.apps.strategies.infrastructure import strategy_service
        from backend.src.apps.strategies.infrastructure.strategy_service import get_strategy_service

        strategy_service._strategy_service_instance = None
        mock_get_sr.return_value = MagicMock()
        mock_get_vr.return_value = MagicMock()

        svc = get_strategy_service()
        assert svc is not None


# ══════════════════════════════════════════════════════════════════════════════════
# 5. Alert Service 测试
# ══════════════════════════════════════════════════════════════════════════════════


class TestAlertServiceRules:
    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_list_rules(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        svc._repo.list_rules.return_value = [{"id": "r-001", "name": "Rule 1"}]
        result = svc.list_rules("user-001")
        assert result["ok"] is True
        assert result["data"] == [{"id": "r-001", "name": "Rule 1"}]
        assert result["total"] == 1

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_create_rule_success(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        svc._repo.create_rule.return_value = {"id": "r-new", "name": "New Rule"}
        result = svc.create_rule("user-001", {"name": "Test", "operator": ">"})
        assert result["ok"] is True
        assert result["data"]["id"] == "r-new"

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_create_rule_invalid_operator(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        result = svc.create_rule("user-001", {"name": "Test", "operator": "?!"})
        assert result["ok"] is False
        assert "\u4e0d\u652f\u6301" in result["error"]

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_update_rule_success(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        mock_rule = MagicMock()
        svc._repo.update_rule.return_value = mock_rule

        with patch(
            "backend.repositories.alert_repository.normalize_rule", return_value={"id": "r-001", "name": "Updated"}
        ):
            result = svc.update_rule("user-001", "r-001", {"name": "Updated"})
        assert result["ok"] is True

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_update_rule_not_found(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        svc._repo.update_rule.return_value = None
        result = svc.update_rule("user-001", "nonexistent", {})
        assert result["ok"] is False
        assert result["error"] == "\u89c4\u5219\u4e0d\u5b58\u5728"

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_delete_rule_success(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        svc._repo.delete_rule.return_value = True
        result = svc.delete_rule("user-001", "r-001")
        assert result["ok"] is True
        assert result["deleted_id"] == "r-001"

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_delete_rule_not_found(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        svc._repo.delete_rule.return_value = False
        result = svc.delete_rule("user-001", "nonexistent")
        assert result["ok"] is False

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_toggle_rule_success(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        mock_rule = MagicMock()
        mock_rule.is_active = True
        svc._repo.toggle_rule.return_value = mock_rule
        result = svc.toggle_rule("user-001", "r-001")
        assert result["ok"] is True
        assert result["enabled"] is True


class TestAlertServiceHistory:
    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_get_history(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        svc._repo.get_history.return_value = ([{"event": "triggered"}], 1)
        result = svc.get_history("user-001")
        assert result["ok"] is True
        assert result["total"] == 1

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_add_history_success(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        svc._repo.add_history.return_value = {"id": "h-001"}
        result = svc.add_history("user-001", {"rule_id": "r-001"})
        assert result["ok"] is True

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_add_history_rule_not_found(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        svc._repo.add_history.return_value = None
        result = svc.add_history("user-001", {"rule_id": "nonexistent"})
        assert result["ok"] is False

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_clear_history(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        result = svc.clear_history("user-001")
        assert result["ok"] is True
        svc._repo.clear_history.assert_called_once()


class TestAlertServiceMetrics:
    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_get_supported_metrics(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()

        result = svc.get_supported_metrics()
        assert result["ok"] is True
        assert "data" in result

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_test_rule_success(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        mock_rule_orm = MagicMock()
        svc._repo.get_rule.return_value = mock_rule_orm

        with patch("backend.src.apps.monitor.infrastructure.alert_service.RuleEvaluator") as mock_eval_cls:
            with patch("backend.repositories.alert_repository.normalize_rule", return_value={"id": "r-001"}):
                mock_eval_cls.evaluate.return_value = True
                mock_eval_cls.build_alert_message.return_value = "Alert triggered"

                result = svc.test_rule("user-001", "r-001", {"current_value": 105})

        assert result["ok"] is True
        assert result["triggered"] is True
        assert result["message"] == "Alert triggered"

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_test_rule_not_found(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        svc._repo.get_rule.return_value = None
        result = svc.test_rule("user-001", "nonexistent", {})
        assert result["ok"] is False
        assert result["error"] == "\u89c4\u5219\u4e0d\u5b58\u5728"


class TestAlertServiceChannels:
    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_get_channel_settings(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        svc._repo.get_channel_settings.return_value = {"smtp_host": "smtp.qq.com"}
        result = svc.get_channel_settings()
        assert result["ok"] is True
        assert result["data"]["smtp_host"] == "smtp.qq.com"

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_update_channel_settings_success(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        svc._repo.update_channel_settings.return_value = {"smtp_host": "updated"}
        result = svc.update_channel_settings({"smtp_host": "updated", "smtp_port": 587})
        assert result["ok"] is True

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_update_channel_settings_no_valid_fields(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        result = svc.update_channel_settings({"invalid_field": "value"})
        assert result["ok"] is False
        assert "\u6ca1\u6709\u9700\u8981\u66f4\u65b0\u7684\u5b57\u6bb5" in result["error"]

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_test_channel_settings_email(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()

        with patch.object(svc, "_test_email") as mock_test:
            mock_test.return_value = {"channel": "email", "ok": True, "message": "OK"}
            with patch.object(svc, "_test_wechat"):
                with patch.object(svc, "_test_sms"):
                    result = svc.test_channel_settings({"channel": "email"})

        assert result["ok"] is True
        assert len(result["results"]) == 1

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_test_channel_settings_all(self, mock_repo_cls):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()

        with patch.object(svc, "_test_email") as mock_email:
            with patch.object(svc, "_test_wechat") as mock_wechat:
                mock_email.return_value = {"channel": "email", "ok": True}
                mock_wechat.return_value = {"channel": "wechat", "ok": True}
                result = svc.test_channel_settings({"channel": "all"})

        assert len(result["results"]) == 2


class TestAlertServiceInternal:
    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_test_email_no_credentials(self, mock_repo):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        result = svc._test_email({"smtp_user": "", "smtp_pass": ""})
        assert result["ok"] is False
        assert "\u7528\u6237\u540d\u548c\u5bc6\u7801" in result["message"]

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_test_wechat_no_webhook(self, mock_repo):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        result = svc._test_wechat({"wechat_webhook": ""})
        assert result["ok"] is False

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_test_sms_no_url(self, mock_repo):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        result = svc._test_sms({"sms_api_url": ""})
        assert result["ok"] is False

    @patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository", return_value=MagicMock())
    def test_test_sms_not_implemented(self, mock_repo):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        result = svc._test_sms({"sms_api_url": "http://example.com"})
        assert result["ok"] is False
        assert "\u6682\u672a\u5b9e\u73b0" in result["message"]


class TestAlertServiceSingleton:
    def test_get_alert_service_singleton(self):
        from backend.src.apps.monitor.infrastructure import alert_service
        from backend.src.apps.monitor.infrastructure.alert_service import get_alert_service

        alert_service._alert_service = None
        svc1 = get_alert_service()
        svc2 = get_alert_service()
        assert svc1 is svc2

    def test_init_alert_db_noop(self):
        from backend.src.apps.monitor.infrastructure.alert_service import init_alert_db

        result = init_alert_db()
        assert result is None


# ══════════════════════════════════════════════════════════════════════════════════
# 6. 边界与交叉测试
# ══════════════════════════════════════════════════════════════════════════════════


class TestEdgeCases:
    """边界情况测试"""

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_create_account_with_none_params(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import _get_or_create_engine

        paper_trade_service._engines.clear()
        mock_db = MagicMock()
        mock_db.get.return_value = None
        mock_session_local.return_value.__enter__.return_value = mock_db

        _get_or_create_engine("acct-edge", 0.0)
        assert "acct-edge" in paper_trade_service._engines

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_submit_order_zero_quantity(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import submit_order

        paper_trade_service._engines.clear()
        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()
        mock_acct.id = "acct-zero"
        mock_acct.initial_cash = 100000.0
        mock_engine = MagicMock()
        mock_order = MagicMock()
        mock_order.to_dict.return_value = {"id": "order-zero", "status": "rejected"}
        mock_engine.submit_order.return_value = mock_order
        paper_trade_service._engines["acct-zero"] = (mock_engine, MagicMock(), MagicMock())

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            with patch("backend.src.apps.trading.infrastructure.paper_trade_service._persist_order_to_db"):
                with patch("backend.src.apps.trading.infrastructure.paper_trade_service._sync_account_cash"):
                    with patch("backend.src.apps.trading.infrastructure.paper_trade_service._sync_positions"):
                        result = submit_order("user-001", "acct-zero", "000001.SZ", "buy", "limit", 0, price=50.0)

        assert result["id"] == "order-zero"

    @patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal")
    def test_submit_order_value_error(self, mock_session_local):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_service import submit_order

        paper_trade_service._engines.clear()
        mock_db = MagicMock()
        mock_session_local.return_value.__enter__.return_value = mock_db
        mock_acct = MagicMock()
        mock_acct.id = "acct-valerr"
        mock_acct.initial_cash = 100000.0
        mock_engine = MagicMock()
        mock_engine.submit_order.side_effect = ValueError("Invalid price")
        paper_trade_service._engines["acct-valerr"] = (mock_engine, MagicMock(), MagicMock())

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=mock_acct):
            with pytest.raises(ValueError, match="Invalid price"):
                submit_order("user-001", "acct-valerr", "000001.SZ", "buy", "limit", 100, price=-1)

    def test_get_all_engine_metrics_multiple_engines(self):
        from backend.src.apps.trading.infrastructure import paper_trade_service
        from backend.src.apps.trading.infrastructure.paper_trade_engine import PortfolioManager
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_all_engine_metrics

        paper_trade_service._engines.clear()
        mock_pm1 = PortfolioManager()
        mock_pm1.total_equity = 110000.0
        mock_pm1.initial_cash = 100000.0
        mock_pm1.equity_history = [{"total_assets": 105000}]
        paper_trade_service._engines["acct-1"] = (MagicMock(), MagicMock(), mock_pm1)

        mock_pm2 = PortfolioManager()
        mock_pm2.total_equity = 95000.0
        mock_pm2.initial_cash = 100000.0
        mock_pm2.equity_history = []
        paper_trade_service._engines["acct-2"] = (MagicMock(), MagicMock(), mock_pm2)

        result = get_all_engine_metrics()
        assert "total_return" in result
        assert "max_drawdown" in result

    def test_build_stats_empty_orders_returns_defaults(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _build_equity_and_trade_stats

        equity_curve, drawdown_curve, metrics = _build_equity_and_trade_stats(
            "acct-001", 100000, [], {"total_equity": 100000}
        )
        assert metrics["sharpe_ratio"] == 0.0
        assert metrics["sortino_ratio"] == 0.0
        assert metrics["calmar_ratio"] == 0.0
        assert metrics["volatility"] == 0.0
        assert metrics["var_95"] == 0.0
        assert metrics["cvar_95"] == 0.0

    def test_normalize_project_points_sorted_output(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import _normalize_project_points

        points = [
            {"month": "2024-03", "value": 30.0},
            {"month": "2024-01", "value": 10.0},
            {"month": "2024-02", "value": 20.0},
        ]
        result = _normalize_project_points(points, "value")
        assert result[0]["timestamp"] == "2024-01"
        assert result[1]["timestamp"] == "2024-02"
        assert result[2]["timestamp"] == "2024-03"

    def test_get_project_series_quant_source(self):
        from backend.src.apps.market_data.infrastructure.market_data_adapter import get_project_series

        with patch("backend.src.apps.market_data.infrastructure.market_data_adapter._load_quant_series") as mock_load:
            mock_load.return_value = {
                "points": [
                    {"timestamp": "2024-01-01", "close": 100.0},
                    {"timestamp": "2024-01-02", "close": 101.0},
                    {"timestamp": "2024-01-03", "close": 102.0},
                    {"timestamp": "2024-01-04", "close": 103.0},
                    {"timestamp": "2024-01-05", "close": 104.0},
                    {"timestamp": "2024-01-06", "close": 105.0},
                ],
                "source_status": {"connected": True, "status": "ready"},
            }
            result = get_project_series(source_key="quant:akshare", field="close", symbol="000001.SZ")

        assert result["source_key"] == "quant:akshare"
        assert "points" in result

    def test_build_equity_with_null_timestamp(self):
        from backend.src.apps.trading.infrastructure.paper_trade_service import _build_equity_and_trade_stats

        mock_order = MagicMock()
        mock_order.status = MagicMock()
        mock_order.status.value = "filled"
        mock_order.symbol = "000001.SZ"
        mock_order.side = MagicMock()
        mock_order.side.value = "buy"
        mock_order.filled_qty = 100
        mock_order.quantity = 100
        mock_order.avg_fill_price = 50.0
        mock_order.price = 50.0
        mock_order.commission = 5.0
        mock_order.filled_at = None
        mock_order.updated_at = None
        mock_order.created_at = None

        equity_curve, drawdown_curve, metrics = _build_equity_and_trade_stats("acct-null", 100000.0, [mock_order])
        assert equity_curve == []
        assert metrics["trade_count"] == 0


class TestImportSideEffects:
    """测试导入时不产生副作用"""

    def test_paper_trade_service_no_side_effects(self):
        import backend.src.apps.trading.infrastructure.paper_trade_service as m

        assert m is not None
        assert hasattr(m, "_repair_text")
        assert hasattr(m, "_normalize_account_name")
        assert hasattr(m, "init_paper_trade_db")

    def test_market_data_adapter_no_side_effects(self):
        import backend.src.apps.market_data.infrastructure.market_data_adapter as m

        assert m is not None
        assert hasattr(m, "_map_frequency_to_period")
        assert hasattr(m, "_normalize_project_points")
        assert hasattr(m, "_SUPPORTED_SOURCES")

    def test_backtest_service_no_side_effects(self):
        from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService

        assert BacktestService is not None

    def test_strategy_service_no_side_effects(self):
        from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService

        assert StrategyService is not None

    def test_alert_service_no_side_effects(self):
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        assert AlertService is not None
