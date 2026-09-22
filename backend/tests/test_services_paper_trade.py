"""测试 paper_trade_service.py - 模拟交易服务层

覆盖 backend/services/paper_trade_service.py 的核心函数：
- _repair_text, _normalize_account_name
- _serialize_account, _serialize_order
- _persist_order_to_db, _sync_account_cash, _sync_positions
- _get_or_create_engine, _restore_engine_from_db
- list_accounts, create_account, delete_account
- get_account_detail, submit_order, list_orders, cancel_order
- update_prices, get_positions, get_account_analysis
- get_monthly_returns, get_all_engine_metrics, get_metric
- _build_equity_and_trade_stats
"""

import os
import sys
from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture
def mock_db_session():
    """Mock 数据库会话"""
    return MagicMock()


@pytest.fixture
def sample_paper_account():
    """创建示例 PaperAccount ORM 对象"""
    from backend.src.db.models.paper_trade import PaperAccount

    return PaperAccount(
        id="test-account-001",
        user_id="user-001",
        name="测试账户",
        initial_cash=100000.0,
        current_cash=95000.0,
        strategy_id="strat-001",
        strategy_name="双均线策略",
        strategy_code="MA crossover code",
        strategy_params='{"period": 20}',
        created_at="2024-01-01T10:00:00",
        updated_at="2024-01-15T12:00:00",
    )


@pytest.fixture
def sample_paper_order():
    """创建示例 PaperOrder ORM 对象"""
    from backend.src.db.models.paper_trade import PaperOrder

    return PaperOrder(
        id="order-001",
        account_id="test-account-001",
        symbol="000001.SZ",
        side="buy",
        order_type="limit",
        quantity=100.0,
        price=10.5,
        stop_price=None,
        status="filled",
        filled_qty=100.0,
        avg_fill_price=10.5,
        commission=2.5,
        reject_reason=None,
        created_at="2024-01-01T10:00:00",
        updated_at="2024-01-01T10:00:01",
        filled_at="2024-01-01T10:00:01",
    )


@pytest.fixture
def sample_paper_position():
    """创建示例 PaperPosition ORM 对象"""
    from backend.src.db.models.paper_trade import PaperPosition

    return PaperPosition(
        account_id="test-account-001",
        symbol="000001.SZ",
        quantity=100.0,
        avg_cost=10.5,
        realized_pnl=0.0,
        last_price=11.0,
        updated_at="2024-01-15T12:00:00",
    )


@pytest.fixture
def mock_engine_components():
    """Mock 引擎组件 (MatchingEngine, OrderManager, PortfolioManager)"""
    mock_engine = MagicMock()
    mock_om = MagicMock()
    mock_pm = MagicMock()

    mock_pm.cash = 95000.0
    mock_pm.initial_cash = 100000.0
    mock_pm.total_equity = 100500.0
    mock_pm.equity_history = []
    mock_pm._positions = {}

    mock_pm.snapshot.return_value = {
        "total_equity": 100500.0,
        "cash": 95000.0,
        "positions": [],
    }

    mock_engine.submit_order.return_value = MagicMock(
        id="order-new-001",
        account_id="test-account-001",
        symbol="000001.SZ",
        side=MagicMock(value="buy"),
        order_type=MagicMock(value="limit"),
        quantity=100.0,
        price=10.5,
        stop_price=None,
        status=MagicMock(value="filled"),
        filled_qty=100.0,
        avg_fill_price=10.5,
        commission=2.5,
        reject_reason=None,
        created_at=datetime(2024, 1, 1, 10, 0, 0),
        updated_at=datetime(2024, 1, 1, 10, 0, 0),
        filled_at=datetime(2024, 1, 1, 10, 0, 0),
        realized_pnl=0,
        to_dict=MagicMock(
            return_value={
                "id": "order-new-001",
                "account_id": "test-account-001",
                "symbol": "000001.SZ",
                "side": "buy",
                "order_type": "limit",
                "quantity": 100.0,
                "price": 10.5,
                "status": "filled",
            }
        ),
    )

    mock_engine.update_prices.return_value = None

    return mock_engine, mock_om, mock_pm


# ── 文本修复辅助测试 ─────────────────────────────────────────────────────────


class TestRepairText:
    """测试 _repair_text 函数"""

    def test_repair_text_none(self):
        """测试 None 输入"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _repair_text

        assert _repair_text(None) is None

    def test_repair_text_non_string(self):
        """测试非字符串输入 - 返回原值"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _repair_text

        # 非字符串但非None时返回原值
        assert _repair_text(123) == 123
        assert _repair_text(45.6) == 45.6

    def test_repair_text_empty(self):
        """测试空字符串"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _repair_text

        result = _repair_text("")
        assert result == ""

    def test_repair_text_whitespace(self):
        """测试纯空白字符串 - 返回空字符串"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _repair_text

        result = _repair_text("   ")
        assert result == ""  # strip() 后为空

    def test_repair_text_null_bytes(self):
        """测试包含空字节的字符串"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _repair_text

        result = _repair_text("test\x00string")
        assert "\x00" not in result

    def test_repair_text_normal(self):
        """测试正常字符串"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _repair_text

        result = _repair_text("正常字符串")
        assert result == "正常字符串"

    def test_repair_text_with_chinese_latin1_to_gbk(self):
        """测试 latin1 编码的中文字符串修复"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _repair_text

        # 模拟编码问题的字符串
        result = _repair_text("测试数据")
        # 正常字符串不会被修复
        assert result is not None


class TestNormalizeAccountName:
    """测试 _normalize_account_name 函数"""

    def test_normalize_account_name_normal(self):
        """测试正常账户名"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _normalize_account_name

        result = _normalize_account_name("我的账户")
        assert result == "我的账户"

    def test_normalize_account_name_empty(self):
        """测试空字符串返回默认值"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _normalize_account_name

        result = _normalize_account_name("")
        assert result == "模拟账户"

    def test_normalize_account_name_none(self):
        """测试 None 返回默认值"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _normalize_account_name

        result = _normalize_account_name(None)
        assert result == "模拟账户"

    def test_normalize_account_name_whitespace(self):
        """测试纯空白字符串返回默认值"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _normalize_account_name

        result = _normalize_account_name("   ")
        assert result == "模拟账户"


# ── ORM 序列化测试 ───────────────────────────────────────────────────────────


class TestSerializeAccount:
    """测试 _serialize_account 函数"""

    def test_serialize_account_basic(self, sample_paper_account):
        """测试基本序列化"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _serialize_account

        result = _serialize_account(sample_paper_account)

        assert result["id"] == "test-account-001"
        assert result["user_id"] == "user-001"
        assert result["name"] == "测试账户"
        assert result["initial_cash"] == 100000.0
        assert result["current_cash"] == 95000.0
        assert result["strategy_id"] == "strat-001"
        assert result["strategy_name"] == "双均线策略"

    def test_serialize_account_null_cash(self):
        """测试空现金值"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _serialize_account
        from backend.src.db.models.paper_trade import PaperAccount

        account = PaperAccount(
            id="acc-002",
            user_id="user-001",
            name="空现金账户",
            initial_cash=None,
            current_cash=None,
            created_at="2024-01-01T10:00:00",
            updated_at="2024-01-01T10:00:00",
        )

        result = _serialize_account(account)
        assert result["initial_cash"] == 0.0
        assert result["current_cash"] == 0.0

    def test_serialize_account_strategy_params(self, sample_paper_account):
        """测试策略参数解析"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _serialize_account

        result = _serialize_account(sample_paper_account)
        assert result["strategy_params"] == {"period": 20}


class TestSerializeOrder:
    """测试 _serialize_order 函数"""

    def test_serialize_order_basic(self, sample_paper_order):
        """测试基本序列化"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _serialize_order

        result = _serialize_order(sample_paper_order)

        assert result["id"] == "order-001"
        assert result["account_id"] == "test-account-001"
        assert result["symbol"] == "000001.SZ"
        assert result["side"] == "buy"
        assert result["order_type"] == "limit"
        assert result["quantity"] == 100.0
        assert result["price"] == 10.5
        assert result["status"] == "filled"
        assert result["filled_qty"] == 100.0
        assert result["avg_fill_price"] == 10.5
        assert result["commission"] == 2.5

    def test_serialize_order_null_price(self):
        """测试空价格值"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _serialize_order
        from backend.src.db.models.paper_trade import PaperOrder

        order = PaperOrder(
            id="order-002",
            account_id="test-account-001",
            symbol="000001.SZ",
            side="buy",
            order_type="market",
            quantity=100.0,
            price=None,
            stop_price=None,
            status="pending",
            created_at="2024-01-01T10:00:00",
            updated_at="2024-01-01T10:00:00",
        )

        result = _serialize_order(order)
        assert result["price"] is None
        assert result["stop_price"] is None


# ── 数据库访问辅助测试 ───────────────────────────────────────────────────────


class TestGetAccount:
    """测试 _get_account 函数"""

    def test_get_account_found(self, mock_db_session, sample_paper_account):
        """测试找到账户"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _get_account
        from backend.src.db.models.paper_trade import PaperAccount

        mock_db_session.query.return_value.filter.return_value.first.return_value = sample_paper_account

        result = _get_account(mock_db_session, "test-account-001", "user-001")

        assert result == sample_paper_account
        mock_db_session.query.assert_called_with(PaperAccount)

    def test_get_account_not_found(self, mock_db_session):
        """测试未找到账户"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _get_account

        mock_db_session.query.return_value.filter.return_value.first.return_value = None

        result = _get_account(mock_db_session, "nonexistent-id", "user-001")

        assert result is None


# ── 公开 Service 方法测试 ────────────────────────────────────────────────────


class TestListAccounts:
    """测试 list_accounts 函数"""

    def test_list_accounts_empty(self):
        """测试空账户列表"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import list_accounts

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session
            mock_session.query.return_value.filter.return_value.order_by.return_value.all.return_value = []

            result = list_accounts("user-001")

            assert result == []

    def test_list_accounts_with_accounts(self, sample_paper_account):
        """测试有账户的情况"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import list_accounts

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session
            mock_session.query.return_value.filter.return_value.order_by.return_value.all.return_value = [
                sample_paper_account
            ]

            result = list_accounts("user-001")

            assert len(result) == 1
            assert result[0]["id"] == "test-account-001"


class TestCreateAccount:
    """测试 create_account 函数"""

    def test_create_account_success(self):
        """测试成功创建账户"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import create_account

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session

            with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_or_create_engine"):
                with patch(
                    "backend.src.apps.trading.infrastructure.paper_trade_service.uuid4",
                    return_value=MagicMock(hex="test-uuid"),
                ):
                    with patch(
                        "backend.src.apps.trading.infrastructure.paper_trade_service._utc_now",
                        return_value="2024-01-01T10:00:00",
                    ):
                        result = create_account(
                            user_id="user-001",
                            name="新账户",
                            initial_cash=100000.0,
                        )

            assert result["user_id"] == "user-001"
            assert result["initial_cash"] == 100000.0
            assert result["current_cash"] == 100000.0
            mock_session.add.assert_called_once()
            mock_session.commit.assert_called_once()

    def test_create_account_with_strategy(self):
        """测试带策略参数创建账户"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import create_account

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session

            with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_or_create_engine"):
                with patch(
                    "backend.src.apps.trading.infrastructure.paper_trade_service.uuid4",
                    return_value=MagicMock(hex="test-uuid"),
                ):
                    with patch(
                        "backend.src.apps.trading.infrastructure.paper_trade_service._utc_now",
                        return_value="2024-01-01T10:00:00",
                    ):
                        result = create_account(
                            user_id="user-001",
                            name="策略账户",
                            initial_cash=200000.0,
                            strategy_id="strat-001",
                            strategy_name="双均线策略",
                            strategy_params={"period": 20, "fast": 5},
                        )

            assert result["strategy_id"] == "strat-001"
            assert result["strategy_params"]["period"] == 20


class TestDeleteAccount:
    """测试 delete_account 函数"""

    def test_delete_account_success(self, sample_paper_account):
        """测试成功删除账户"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import delete_account

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session

            # Mock _get_account
            with patch(
                "backend.src.apps.trading.infrastructure.paper_trade_service._get_account",
                return_value=sample_paper_account,
            ):
                with patch.dict(
                    "backend.src.apps.trading.infrastructure.paper_trade_service._engines",
                    {"test-account-001": (MagicMock(), MagicMock(), MagicMock())},
                ):
                    result = delete_account("user-001", "test-account-001")

            assert result["deleted"] is True
            assert result["id"] == "test-account-001"
            mock_session.delete.assert_called_once()

    def test_delete_account_not_found(self):
        """测试删除不存在的账户"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import delete_account

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session

            with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=None):
                with pytest.raises(ValueError, match="账户不存在"):
                    delete_account("user-001", "nonexistent-id")


class TestGetAccountDetail:
    """测试 get_account_detail 函数"""

    def test_get_account_detail_success(self, sample_paper_account):
        """测试获取账户详情"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_account_detail

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session

            with patch(
                "backend.src.apps.trading.infrastructure.paper_trade_service._get_account",
                return_value=sample_paper_account,
            ):
                with patch(
                    "backend.src.apps.trading.infrastructure.paper_trade_service._get_or_create_engine"
                ) as mock_get_engine:
                    mock_engine = MagicMock()
                    mock_om = MagicMock()
                    mock_pm = MagicMock()
                    mock_pm.snapshot.return_value = {"total_equity": 100500.0, "cash": 95000.0}
                    mock_get_engine.return_value = (mock_engine, mock_om, mock_pm)

                    with patch.dict(
                        "backend.src.apps.trading.infrastructure.paper_trade_service._engines",
                        {"test-account-001": (mock_engine, mock_om, mock_pm)},
                    ):
                        result = get_account_detail("user-001", "test-account-001")

            assert result["id"] == "test-account-001"
            assert "snapshot" in result
            assert result["snapshot"]["total_equity"] == 100500.0

    def test_get_account_detail_not_found(self):
        """测试获取不存在的账户详情"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_account_detail

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session

            with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=None):
                with pytest.raises(ValueError, match="账户不存在"):
                    get_account_detail("user-001", "nonexistent-id")


class TestSubmitOrder:
    """测试 submit_order 函数"""

    def test_submit_order_success(self, sample_paper_account):
        """测试成功提交订单"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import submit_order

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session

            with patch(
                "backend.src.apps.trading.infrastructure.paper_trade_service._get_account",
                return_value=sample_paper_account,
            ):
                with patch(
                    "backend.src.apps.trading.infrastructure.paper_trade_service._get_or_create_engine"
                ) as mock_get_engine:
                    mock_engine = MagicMock()
                    mock_om = MagicMock()
                    mock_pm = MagicMock()
                    mock_engine.submit_order.return_value = MagicMock(
                        id="order-new",
                        to_dict=MagicMock(return_value={"id": "order-new", "symbol": "000001.SZ"}),
                    )
                    mock_get_engine.return_value = (mock_engine, mock_om, mock_pm)

                    with patch("backend.src.apps.trading.infrastructure.paper_trade_service._persist_order_to_db"):
                        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._sync_account_cash"):
                            with patch("backend.src.apps.trading.infrastructure.paper_trade_service._sync_positions"):
                                with patch.dict(
                                    "backend.src.apps.trading.infrastructure.paper_trade_service._engines",
                                    {"test-account-001": (mock_engine, mock_om, mock_pm)},
                                ):
                                    result = submit_order(
                                        user_id="user-001",
                                        account_id="test-account-001",
                                        symbol="000001.SZ",
                                        side="buy",
                                        order_type="limit",
                                        quantity=100.0,
                                        price=10.5,
                                    )

            assert result["id"] == "order-new"

    def test_submit_order_account_not_found(self):
        """测试账户不存在时提交订单"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import submit_order

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session

            with patch("backend.src.apps.trading.infrastructure.paper_trade_service._get_account", return_value=None):
                with pytest.raises(ValueError, match="账户不存在"):
                    submit_order(
                        user_id="user-001",
                        account_id="nonexistent-id",
                        symbol="000001.SZ",
                        side="buy",
                        order_type="limit",
                        quantity=100.0,
                    )


class TestListOrders:
    """测试 list_orders 函数"""

    def test_list_orders_with_engine(self, sample_paper_account):
        """测试从引擎获取订单列表"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import list_orders

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session

            with patch(
                "backend.src.apps.trading.infrastructure.paper_trade_service._get_account",
                return_value=sample_paper_account,
            ):
                mock_engine = MagicMock()
                mock_om = MagicMock()
                mock_pm = MagicMock()

                mock_order = MagicMock()
                mock_order.to_dict.return_value = {"id": "order-001", "symbol": "000001.SZ"}
                mock_om.list_orders.return_value = [mock_order]

                with patch.dict(
                    "backend.src.apps.trading.infrastructure.paper_trade_service._engines",
                    {"test-account-001": (mock_engine, mock_om, mock_pm)},
                ):
                    with patch("backend.src.apps.trading.infrastructure.paper_trade_service._persist_order_to_db"):
                        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._sync_account_cash"):
                            result = list_orders("user-001", "test-account-001")

            assert len(result) == 1
            assert result[0]["id"] == "order-001"

    def test_list_orders_from_db(self, sample_paper_account, sample_paper_order):
        """测试从数据库获取订单列表（引擎未加载）"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import list_orders

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session

            with patch(
                "backend.src.apps.trading.infrastructure.paper_trade_service._get_account",
                return_value=sample_paper_account,
            ):
                with patch.dict("backend.src.apps.trading.infrastructure.paper_trade_service._engines", {}, clear=True):
                    mock_query = MagicMock()
                    mock_query.filter.return_value = mock_query
                    mock_query.order_by.return_value.limit.return_value.all.return_value = [sample_paper_order]
                    mock_session.query.return_value = mock_query

                    result = list_orders("user-001", "test-account-001")

            assert len(result) == 1
            assert result[0]["id"] == "order-001"


class TestCancelOrder:
    """测试 cancel_order 函数"""

    def test_cancel_order_success(self, sample_paper_account):
        """测试成功撤单"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import cancel_order

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session

            with patch(
                "backend.src.apps.trading.infrastructure.paper_trade_service._get_account",
                return_value=sample_paper_account,
            ):
                mock_engine = MagicMock()
                mock_om = MagicMock()
                mock_pm = MagicMock()

                mock_order = MagicMock()
                mock_order.to_dict.return_value = {"id": "order-001", "status": "canceled"}
                mock_om.cancel_order.return_value = mock_order

                with patch.dict(
                    "backend.src.apps.trading.infrastructure.paper_trade_service._engines",
                    {"test-account-001": (mock_engine, mock_om, mock_pm)},
                ):
                    with patch("backend.src.apps.trading.infrastructure.paper_trade_service._persist_order_to_db"):
                        result = cancel_order("user-001", "test-account-001", "order-001")

            assert result["status"] == "canceled"

    def test_cancel_order_not_found(self, sample_paper_account):
        """测试撤单订单不存在"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import cancel_order

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session

            with patch(
                "backend.src.apps.trading.infrastructure.paper_trade_service._get_account",
                return_value=sample_paper_account,
            ):
                mock_engine = MagicMock()
                mock_om = MagicMock()
                mock_pm = MagicMock()
                mock_om.cancel_order.return_value = None

                with patch.dict(
                    "backend.src.apps.trading.infrastructure.paper_trade_service._engines",
                    {"test-account-001": (mock_engine, mock_om, mock_pm)},
                ):
                    with pytest.raises(ValueError, match="订单不存在"):
                        cancel_order("user-001", "test-account-001", "nonexistent-order")


class TestUpdatePrices:
    """测试 update_prices 函数"""

    def test_update_prices_success(self, sample_paper_account):
        """测试成功更新价格"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import update_prices

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session

            with patch(
                "backend.src.apps.trading.infrastructure.paper_trade_service._get_account",
                return_value=sample_paper_account,
            ):
                mock_engine = MagicMock()
                mock_om = MagicMock()
                mock_om.list_orders.return_value = []
                mock_pm = MagicMock()
                mock_pm.snapshot.return_value = {"total_equity": 101000.0}

                with patch.dict(
                    "backend.src.apps.trading.infrastructure.paper_trade_service._engines",
                    {"test-account-001": (mock_engine, mock_om, mock_pm)},
                ):
                    with patch("backend.src.apps.trading.infrastructure.paper_trade_service._persist_order_to_db"):
                        with patch("backend.src.apps.trading.infrastructure.paper_trade_service._sync_account_cash"):
                            with patch("backend.src.apps.trading.infrastructure.paper_trade_service._sync_positions"):
                                result = update_prices("user-001", "test-account-001", {"000001.SZ": 11.5})

            assert result["total_equity"] == 101000.0
            mock_engine.update_prices.assert_called_once_with({"000001.SZ": 11.5})


class TestGetPositions:
    """测试 get_positions 函数"""

    def test_get_positions_success(self, sample_paper_account):
        """测试获取持仓"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_positions

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session

            with patch(
                "backend.src.apps.trading.infrastructure.paper_trade_service._get_account",
                return_value=sample_paper_account,
            ):
                with patch(
                    "backend.src.apps.trading.infrastructure.paper_trade_service._get_or_create_engine"
                ) as mock_get_engine:
                    mock_engine = MagicMock()
                    mock_om = MagicMock()
                    mock_pm = MagicMock()
                    mock_pm.list_positions.return_value = [{"symbol": "000001.SZ", "quantity": 100.0, "avg_cost": 10.5}]
                    mock_get_engine.return_value = (mock_engine, mock_om, mock_pm)

                    with patch.dict(
                        "backend.src.apps.trading.infrastructure.paper_trade_service._engines",
                        {"test-account-001": (mock_engine, mock_om, mock_pm)},
                    ):
                        result = get_positions("user-001", "test-account-001")

            assert len(result) == 1
            assert result[0]["symbol"] == "000001.SZ"


# ── 绩效计算测试 ─────────────────────────────────────────────────────────────


class TestBuildEquityAndTradeStats:
    """测试 _build_equity_and_trade_stats 函数"""

    def test_build_equity_with_no_orders(self):
        """测试无订单情况"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _build_equity_and_trade_stats

        equity_curve, drawdown_curve, metrics = _build_equity_and_trade_stats(
            account_id="test-account-001",
            initial_cash=100000.0,
            orders=[],
            current_snapshot={"total_equity": 100000.0},
        )

        assert equity_curve == []
        assert drawdown_curve == []
        assert metrics["initial_capital"] == 100000.0
        assert metrics["total_return"] == 0.0
        assert metrics["trade_count"] == 0

    def test_build_equity_with_orders(self):
        """测试有订单情况"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _build_equity_and_trade_stats

        mock_order1 = MagicMock()
        mock_order1.symbol = "000001.SZ"
        mock_order1.status = MagicMock(value="filled")
        mock_order1.side = MagicMock(value="buy")
        mock_order1.filled_qty = 100.0
        mock_order1.avg_fill_price = 10.0
        mock_order1.price = 10.0
        mock_order1.commission = 1.0
        mock_order1.filled_at = datetime(2024, 1, 2)
        mock_order1.updated_at = datetime(2024, 1, 2)
        mock_order1.created_at = datetime(2024, 1, 2)

        mock_order2 = MagicMock()
        mock_order2.symbol = "000001.SZ"
        mock_order2.status = MagicMock(value="filled")
        mock_order2.side = MagicMock(value="sell")
        mock_order2.filled_qty = 100.0
        mock_order2.avg_fill_price = 11.0
        mock_order2.price = 11.0
        mock_order2.commission = 1.0
        mock_order2.filled_at = datetime(2024, 1, 5)
        mock_order2.updated_at = datetime(2024, 1, 5)
        mock_order2.created_at = datetime(2024, 1, 5)

        orders = [mock_order1, mock_order2]

        equity_curve, drawdown_curve, metrics = _build_equity_and_trade_stats(
            account_id="test-account-001",
            initial_cash=100000.0,
            orders=orders,
        )

        assert len(equity_curve) == 2
        assert len(drawdown_curve) == 2
        # 卖出订单有盈利
        assert metrics["trade_count"] == 1  # 只有卖出才算交易
        assert metrics["win_rate"] == 100.0


# ── 引擎管理测试 ──────────────────────────────────────────────────────────────


class TestGetOrCreateEngine:
    """测试 _get_or_create_engine 函数"""

    def test_get_existing_engine(self):
        """测试获取已存在的引擎"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _get_or_create_engine

        with patch.dict("backend.src.apps.trading.infrastructure.paper_trade_service._engines", {}):
            # 清理后重新测试
            pass

        # 模拟已有引擎的情况
        from backend.src.apps.trading.infrastructure.paper_trade_service import _engines

        _engines.clear()

        mock_engine = MagicMock()
        mock_om = MagicMock()
        mock_pm = MagicMock()
        _engines["test-account-001"] = (mock_engine, mock_om, mock_pm)

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal"):
            with patch(
                "backend.src.apps.trading.infrastructure.paper_trade_service._restore_engine_from_db"
            ) as mock_restore:
                _result = _get_or_create_engine("test-account-001", 100000.0)

        # 应该返回已存在的引擎，不调用 _restore_engine_from_db
        mock_restore.assert_not_called()

        # 清理
        _engines.pop("test-account-001", None)

    def test_create_new_engine(self):
        """测试创建新引擎"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _engines, _get_or_create_engine

        _engines.clear()

        # 确保测试开始时没有引擎
        assert "new-account" not in _engines

        with patch("backend.src.apps.trading.infrastructure.paper_trade_service.SessionLocal") as mock_session_local:
            mock_session = MagicMock()
            mock_session.__enter__ = MagicMock(return_value=mock_session)
            mock_session.__exit__ = MagicMock(return_value=None)
            mock_session_local.return_value = mock_session
            mock_session.get.return_value = None

            # 引擎组件在函数内部导入，需要 patch 实际模块
            with patch(
                "backend.src.apps.trading.infrastructure.paper_trade_engine.MatchingEngine"
            ) as MockMatchingEngine:
                with patch(
                    "backend.src.apps.trading.infrastructure.paper_trade_engine.OrderManager"
                ) as MockOrderManager:
                    with patch(
                        "backend.src.apps.trading.infrastructure.paper_trade_engine.PortfolioManager"
                    ) as MockPortfolioManager:
                        mock_pm_instance = MagicMock()
                        mock_om_instance = MagicMock()
                        mock_engine_instance = MagicMock()
                        MockPortfolioManager.return_value = mock_pm_instance
                        MockOrderManager.return_value = mock_om_instance
                        MockMatchingEngine.return_value = mock_engine_instance

                        result = _get_or_create_engine("new-account", 100000.0)
                        _ = result  # for future assertion

        assert "new-account" in _engines

        # 清理
        _engines.pop("new-account", None)


class TestGetAllEngineMetrics:
    """测试 get_all_engine_metrics 函数"""

    def test_get_all_engine_metrics_empty(self):
        """测试空引擎列表"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _engines

        _engines.clear()

        from backend.src.apps.trading.infrastructure.paper_trade_service import get_all_engine_metrics

        result = get_all_engine_metrics()

        assert result == {}

    def test_get_all_engine_metrics_with_engines(self):
        """测试有引擎的情况"""
        from backend.src.apps.trading.infrastructure.paper_trade_engine import PortfolioManager
        from backend.src.apps.trading.infrastructure.paper_trade_service import _engines

        _engines.clear()

        mock_engine = MagicMock()
        mock_om = MagicMock()
        # 需要是 PortfolioManager 的实例才能通过 isinstance 检查
        mock_pm = MagicMock(spec=PortfolioManager)
        mock_pm.total_equity = 105000.0
        mock_pm.initial_cash = 100000.0
        mock_pm.equity_history = []

        _engines["acc-001"] = (mock_engine, mock_om, mock_pm)

        from backend.src.apps.trading.infrastructure.paper_trade_service import get_all_engine_metrics

        result = get_all_engine_metrics()

        assert "total_return" in result
        assert "daily_return" in result
        assert "max_drawdown" in result
        # 收益率为正数 (允许浮点精度误差)
        assert abs(result["total_return"] - 0.05) < 0.0001  # 5%

        # 清理
        _engines.pop("acc-001", None)


class TestGetMetric:
    """测试 get_metric 函数"""

    def test_get_metric_from_existing(self):
        """测试从已存在的指标获取"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_metric

        with patch(
            "backend.src.apps.trading.infrastructure.paper_trade_service.get_all_engine_metrics"
        ) as mock_get_all:
            mock_get_all.return_value = {
                "total_return": 0.05,
                "max_drawdown": 0.1,
            }

            result = get_metric("total_return")

        assert result == 0.05

    def test_get_metric_not_found(self):
        """测试获取不存在的指标"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_metric

        with patch(
            "backend.src.apps.trading.infrastructure.paper_trade_service.get_all_engine_metrics"
        ) as mock_get_all:
            mock_get_all.return_value = {"total_return": 0.05}

            result = get_metric("nonexistent_metric")

        assert result is None

    def test_get_metric_from_map(self):
        """测试从指定映射获取"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import get_metric

        result = get_metric("custom_metric", {"custom_metric": 42.5})

        assert result == 42.5


class TestPersistOrderToDb:
    """测试 _persist_order_to_db 函数"""

    def test_persist_new_order(self, mock_db_session):
        """测试持久化新订单"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _persist_order_to_db

        mock_order = MagicMock()
        mock_order.id = "new-order-001"
        mock_order.account_id = "test-account-001"
        mock_order.symbol = "000001.SZ"
        mock_order.side = MagicMock(value="buy")
        mock_order.order_type = MagicMock(value="limit")
        mock_order.quantity = 100.0
        mock_order.price = 10.5
        mock_order.stop_price = None
        mock_order.status = MagicMock(value="pending")
        mock_order.filled_qty = 0.0
        mock_order.avg_fill_price = 0.0
        mock_order.commission = 0.0
        mock_order.reject_reason = None
        mock_order.updated_at = None
        mock_order.created_at = None
        mock_order.filled_at = None

        mock_db_session.get.return_value = None

        _persist_order_to_db(mock_db_session, mock_order)

        # _persist_order_to_db 调用 add 但不调用 commit（由调用方负责）
        mock_db_session.add.assert_called_once()

    def test_persist_existing_order(self, mock_db_session, sample_paper_order):
        """测试更新已存在的订单"""
        from backend.src.apps.trading.infrastructure.paper_trade_service import _persist_order_to_db

        mock_order = MagicMock()
        mock_order.id = "order-001"
        mock_order.account_id = "test-account-001"
        mock_order.symbol = "000001.SZ"
        mock_order.side = MagicMock(value="filled")
        mock_order.order_type = MagicMock(value="limit")
        mock_order.quantity = 100.0
        mock_order.price = 10.5
        mock_order.stop_price = None
        mock_order.status = MagicMock(value="filled")
        mock_order.filled_qty = 100.0
        mock_order.avg_fill_price = 10.5
        mock_order.commission = 2.5
        mock_order.reject_reason = None
        mock_order.updated_at = datetime(2024, 1, 1, 10, 0, 1)
        mock_order.created_at = datetime(2024, 1, 1, 10, 0, 0)
        mock_order.filled_at = datetime(2024, 1, 1, 10, 0, 1)

        mock_db_session.get.return_value = sample_paper_order

        _persist_order_to_db(mock_db_session, mock_order)

        assert sample_paper_order.status == "filled"
        assert sample_paper_order.filled_qty == 100.0
        mock_db_session.add.assert_not_called()
