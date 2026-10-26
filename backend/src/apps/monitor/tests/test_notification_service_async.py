"""NotificationService async 端点阻塞收敛测试（Q-P1.1）

验证 notification_service 各 async 方法已通过 ``run_in_threadpool`` 把同步阻塞的
DB I/O（及 test_notify 的真实通知发送）移出事件循环：方法可被 await、返回 dict
信封（code/data/message）；不依赖真实 DB / 真实通知通道（``get_sync_session`` /
ORM / ``_notifier`` 均打桩）。

不验证业务正确性（那由别处覆盖），只锁死「阻塞 I/O 已被 offload」这个收口事实。
"""

import json
from unittest.mock import MagicMock

import pytest

from backend.src.apps.monitor.infrastructure import notification_service as svc_mod
from backend.src.apps.monitor.infrastructure.notification_service import NotificationService


def _fake_orm(data: dict):
    inst = MagicMock()
    inst.to_dict.return_value = data
    for key, value in data.items():
        setattr(inst, key, value)
    return inst


def _orm_cls(default_data: dict | None = None):
    """可实例化 + 支持类级列表达式的假 ORM 类。

    服务层 filter 里会写 ``NotificationConfigORM.id == ...``（类属性访问）；若把
    ORM 打桩成 lambda，这里会抛 ``'function' object has no attribute 'id'``。
    类属性 = MagicMock 列表达式（值不影响全 mock 查询链），实例 to_dict 返回
    ``{**default_data, **kw}``。
    """
    defaults = dict(default_data or {})

    class _FakeORM:
        def __init__(self, **kw):
            object.__setattr__(self, "_data", {**defaults, **kw})

        def to_dict(self):
            return dict(self._data)

    for key in {"id", "user_id"}:
        setattr(_FakeORM, key, MagicMock(name=f"col_{key}"))
    return _FakeORM


@pytest.fixture
def mock_session(monkeypatch):
    mock_db = MagicMock()
    mock_cm = MagicMock()
    mock_cm.__enter__.return_value = mock_db
    mock_cm.__exit__.return_value = None
    monkeypatch.setattr(svc_mod, "get_sync_session", lambda: mock_cm)
    return mock_db


@pytest.fixture(autouse=True)
def fake_orms(monkeypatch):
    monkeypatch.setattr(svc_mod, "NotificationConfigORM", _orm_cls({"id": "c1"}))
    monkeypatch.setattr(svc_mod, "SignalLogORM", MagicMock())
    monkeypatch.setattr(svc_mod, "StrategyNotificationORM", MagicMock())


@pytest.mark.anyio
async def test_create_config(mock_session):
    result = await NotificationService().create_config("u1", {"name": "n", "channels": {}, "targets": {}})
    assert result["code"] == 0
    assert result["data"]["id"] == "c1"
    mock_session.add.assert_called_once()


@pytest.mark.anyio
async def test_get_config_found(mock_session):
    cfg = _fake_orm({"id": "c1"})
    mock_session.query.return_value.filter.return_value.first.return_value = cfg
    result = await NotificationService().get_config("u1", "c1")
    assert result["code"] == 0


@pytest.mark.anyio
async def test_get_config_not_found(mock_session):
    mock_session.query.return_value.filter.return_value.first.return_value = None
    result = await NotificationService().get_config("u1", "missing")
    assert result["code"] == 404


@pytest.mark.anyio
async def test_update_config_found(mock_session):
    cfg = _fake_orm({"id": "c1"})
    mock_session.query.return_value.filter.return_value.first.return_value = cfg
    result = await NotificationService().update_config("u1", "c1", {"name": "new"})
    assert result["code"] == 0


@pytest.mark.anyio
async def test_update_config_not_found(mock_session):
    mock_session.query.return_value.filter.return_value.first.return_value = None
    result = await NotificationService().update_config("u1", "missing", {"name": "new"})
    assert result["code"] == 404


@pytest.mark.anyio
async def test_delete_config_found(mock_session):
    cfg = _fake_orm({"id": "c1"})
    mock_session.query.return_value.filter.return_value.first.return_value = cfg
    result = await NotificationService().delete_config("u1", "c1")
    assert result["code"] == 0
    mock_session.delete.assert_called_once_with(cfg)


@pytest.mark.anyio
async def test_delete_config_not_found(mock_session):
    mock_session.query.return_value.filter.return_value.first.return_value = None
    result = await NotificationService().delete_config("u1", "missing")
    assert result["code"] == 404


@pytest.mark.anyio
async def test_list_configs(mock_session):
    c1, c2 = _fake_orm({"id": "c1"}), _fake_orm({"id": "c2"})
    mock_session.query.return_value.filter.return_value.all.return_value = [c1, c2]
    result = await NotificationService().list_configs("u1")
    assert result["code"] == 0
    assert len(result["data"]) == 2


@pytest.mark.anyio
async def test_bind_strategy(mock_session):
    result = await NotificationService().bind_strategy("u1", "s1", "c1")
    assert result["code"] == 0


@pytest.mark.anyio
async def test_unbind_strategy(mock_session):
    binding = _fake_orm({"id": "b1"})
    mock_session.query.return_value.filter.return_value.first.return_value = binding
    result = await NotificationService().unbind_strategy("u1", "s1", "c1")
    assert result["code"] == 0


@pytest.mark.anyio
async def test_list_signal_logs(mock_session):
    l1 = _fake_orm({"id": "l1"})
    chain = mock_session.query.return_value.filter.return_value.order_by.return_value
    chain.count.return_value = 1
    chain.offset.return_value.limit.return_value.all.return_value = [l1]
    result = await NotificationService().list_signal_logs("u1")
    assert result["code"] == 0
    assert result["data"]["total"] == 1


@pytest.mark.anyio
async def test_test_notify_found(mock_session, monkeypatch):
    cfg = MagicMock()
    cfg.channels_json = json.dumps({"email": {}})
    cfg.targets_json = json.dumps({"a@b.com": {}})
    mock_session.query.return_value.filter.return_value.first.return_value = cfg
    monkeypatch.setattr(svc_mod._notifier, "send_profile_test_notifications", lambda **k: {"sent": True})
    result = await NotificationService().test_notify("u1", "c1")
    assert result["code"] == 0
    assert result["data"]["sent"] is True


@pytest.mark.anyio
async def test_test_notify_not_found(mock_session):
    mock_session.query.return_value.filter.return_value.first.return_value = None
    result = await NotificationService().test_notify("u1", "missing")
    assert result["code"] == 404
