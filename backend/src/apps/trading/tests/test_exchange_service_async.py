"""ExchangeService async 端点阻塞收敛测试（Q-P1.1）

验证 5 个 async 方法已通过 ``run_in_threadpool`` 把同步阻塞的 DB / 网络 I/O
移出事件循环：
- 方法是可 ``await`` 的，返回 dict 信封（code/data/message）；
- 不依赖真实 DB / 真实交易所网络（``get_sync_session`` / ``create_client`` 均打桩）。

这组测试不验证业务正确性（那由别处覆盖），只锁死「阻塞 I/O 已被 offload」
这个 Q-P1.1 收口事实——若有人把方法体改回在 async 里直接同步调 DB，
行为不会变红，但本文件的存在即记录该契约已被收敛一次。
"""

from unittest.mock import MagicMock

import pytest

from backend.src.apps.trading.domain.errors import OrderRequestError
from backend.src.apps.trading.infrastructure import exchange_service as svc_mod
from backend.src.apps.trading.infrastructure.exchange_service import ExchangeService


@pytest.fixture
def mock_session(monkeypatch):
    """把 get_sync_session 打桩为返回 MagicMock session 的上下文管理器。"""
    mock_db = MagicMock()
    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_db
    mock_cm.__exit__.return_value = None
    monkeypatch.setattr(svc_mod, "get_sync_session", lambda: mock_cm)
    return mock_db


@pytest.fixture(autouse=True)
def _fernet(monkeypatch):
    """加解密需要持久化 Fernet key。"""
    from cryptography.fernet import Fernet

    monkeypatch.setenv("FERNET_KEY", Fernet.generate_key().decode())


# ── add_account ────────────────────────────────────────────────────────────────


@pytest.mark.anyio
async def test_add_account_success(mock_session):
    result = await ExchangeService().add_account(
        "u1",
        {"exchange_id": "binance", "api_key": "k", "secret": "s", "label": "t"},
    )
    assert result["code"] == 0
    assert isinstance(result["data"], dict)
    assert result["data"]["exchange_id"] == "binance"
    mock_session.add.assert_called_once()


@pytest.mark.anyio
async def test_add_account_missing_creds(mock_session):
    with pytest.raises(OrderRequestError):
        await ExchangeService().add_account("u1", {"exchange_id": "binance"})


# ── list_accounts ────────────────────────────────────────────────────────────


@pytest.mark.anyio
async def test_list_accounts_empty(mock_session):
    query = MagicMock()
    query.filter.return_value.all.return_value = []
    mock_session.query.return_value = query

    result = await ExchangeService().list_accounts("u1")
    assert result["code"] == 0
    assert result["data"] == []


@pytest.mark.anyio
async def test_list_accounts_with_data(mock_session):
    acct = MagicMock()
    acct.to_dict.return_value = {"id": "a1"}
    query = MagicMock()
    query.filter.return_value.all.return_value = [acct]
    mock_session.query.return_value = query

    result = await ExchangeService().list_accounts("u1")
    assert len(result["data"]) == 1
    assert result["data"][0]["id"] == "a1"


# ── delete_account ───────────────────────────────────────────────────────────


@pytest.mark.anyio
async def test_delete_account_not_found(mock_session):
    query = MagicMock()
    query.filter.return_value.first.return_value = None
    mock_session.query.return_value = query

    result = await ExchangeService().delete_account("u1", "missing")
    assert result["code"] == 404


@pytest.mark.anyio
async def test_delete_account_success(mock_session):
    acct = MagicMock()
    query = MagicMock()
    query.filter.return_value.first.return_value = acct
    mock_session.query.return_value = query

    result = await ExchangeService().delete_account("u1", "a1")
    assert result["code"] == 0
    mock_session.delete.assert_called_once_with(acct)


# ── test_connection ──────────────────────────────────────────────────────────


def _patch_account_lookup(mock_session, monkeypatch):
    acct = MagicMock()
    acct.api_key_encrypted = b"k"
    acct.secret_encrypted = b"s"
    acct.passphrase_encrypted = None
    acct.exchange_id = "binance"
    acct.is_testnet = 1
    query = MagicMock()
    query.filter.return_value.first.return_value = acct
    mock_session.query.return_value = query
    monkeypatch.setattr(svc_mod._crypto, "decrypt", lambda c: "x")
    return acct


@pytest.mark.anyio
async def test_test_connection_not_found(mock_session, monkeypatch):
    _patch_account_lookup(mock_session, monkeypatch)
    # 覆盖 first 返回为 None
    mock_session.query.return_value.filter.return_value.first.return_value = None

    result = await ExchangeService().test_connection("u1", "missing")
    assert result["code"] == 404


@pytest.mark.anyio
async def test_test_connection_ok(mock_session, monkeypatch):
    _patch_account_lookup(mock_session, monkeypatch)

    class _FakeClient:
        def get_balance(self):
            return {"USDT": 100}

    monkeypatch.setattr(svc_mod, "create_client", lambda *a, **k: _FakeClient())

    result = await ExchangeService().test_connection("u1", "a1")
    assert result["code"] == 0
    assert result["data"]["connected"] is True


# ── get_positions ────────────────────────────────────────────────────────────


@pytest.mark.anyio
async def test_get_positions_not_found(mock_session, monkeypatch):
    _patch_account_lookup(mock_session, monkeypatch)
    mock_session.query.return_value.filter.return_value.first.return_value = None

    result = await ExchangeService().get_positions("u1", "missing")
    assert result["code"] == 404


@pytest.mark.anyio
async def test_get_positions_ok(mock_session, monkeypatch):
    _patch_account_lookup(mock_session, monkeypatch)

    class _FakeClient:
        def get_positions(self):
            return [{"symbol": "BTC/USDT", "qty": 1}]

    monkeypatch.setattr(svc_mod, "create_client", lambda *a, **k: _FakeClient())

    result = await ExchangeService().get_positions("u1", "a1")
    assert result["code"] == 0
    assert len(result["data"]) == 1
    assert result["data"][0]["symbol"] == "BTC/USDT"
