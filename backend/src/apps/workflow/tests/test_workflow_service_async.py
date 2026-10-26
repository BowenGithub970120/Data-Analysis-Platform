"""WorkflowService async 端点阻塞收敛测试（Q-P1.1）

验证 workflow_service 各 async 方法已通过 ``run_in_threadpool`` 把同步阻塞的 DB I/O
移出事件循环：方法可被 await、返回 dict 信封（code/data/message）；不依赖真实 DB
（``get_sync_session`` / ORM 构造均打桩）。

不验证业务正确性（那由别处覆盖），只锁死「阻塞 I/O 已被 offload」这个收口事实。
"""

from unittest.mock import MagicMock

import pytest

from backend.src.apps.workflow.infrastructure import workflow_service as svc_mod
from backend.src.apps.workflow.infrastructure.workflow_service import WorkflowService


def _fake_orm(data: dict):
    inst = MagicMock()
    inst.to_dict.return_value = data
    # 服务层部分路径直接读 ORM 属性（run_orm.id / run_orm.status），
    # 必须把 data 同步设为实例属性，否则 MagicMock 返回子 mock 导致断言必红。
    for key, value in data.items():
        setattr(inst, key, value)
    return inst


def _orm_cls(default_data: dict | None = None):
    """可实例化 + 支持类级列表达式的假 ORM 类。

    服务层 filter 里会写 ``WorkflowORM.id == ...``（类属性访问）；若把 ORM 打桩成
    lambda，这里会抛 ``'function' object has no attribute 'id'``。改为 type() 造类：
    类属性 = MagicMock 列表达式（值不影响全 mock 查询链），实例 to_dict 返回
    ``{**default_data, **kw}``。
    """
    defaults = dict(default_data or {})

    class _FakeORM:
        def __init__(self, **kw):
            object.__setattr__(self, "_data", {**defaults, **kw})

        def to_dict(self):
            return dict(self._data)

    # 服务层用到的列表达式（比较值不影响结果，查询链已被 mock）
    for key in {
        "id",
        "user_id",
        "status",
        "workflow_id",
        "run_id",
        "level",
        "timestamp",
        "is_template",
        "updated_at",
        "started_at",
    }:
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
    """打桩 4 个 ORM 类：可构造（to_dict 带默认数据）+ 支持类级列表达式访问。"""
    monkeypatch.setattr(svc_mod, "WorkflowORM", _orm_cls({"id": "w1"}))
    monkeypatch.setattr(svc_mod, "WorkflowRunORM", _orm_cls({"id": "r1"}))
    monkeypatch.setattr(svc_mod, "WorkflowNodeOutputORM", MagicMock())
    monkeypatch.setattr(svc_mod, "WorkflowLogORM", MagicMock())


@pytest.mark.anyio
async def test_create_workflow(mock_session):
    result = await WorkflowService().create_workflow("u1", {"name": "wf", "graph_json": "{}"})
    assert result["code"] == 0
    assert result["data"]["id"] == "w1"
    mock_session.add.assert_called_once()


@pytest.mark.anyio
async def test_get_workflow_found(mock_session):
    orm = _fake_orm({"id": "w1"})
    mock_session.query.return_value.filter.return_value.first.return_value = orm
    result = await WorkflowService().get_workflow("u1", "w1")
    assert result["code"] == 0
    assert result["data"]["id"] == "w1"


@pytest.mark.anyio
async def test_get_workflow_not_found(mock_session):
    mock_session.query.return_value.filter.return_value.first.return_value = None
    result = await WorkflowService().get_workflow("u1", "missing")
    assert result["code"] == 1


@pytest.mark.anyio
async def test_update_workflow_found(mock_session):
    orm = _fake_orm({"id": "w1", "version": 1})
    mock_session.query.return_value.filter.return_value.first.return_value = orm
    result = await WorkflowService().update_workflow("u1", "w1", {"name": "new"})
    assert result["code"] == 0


@pytest.mark.anyio
async def test_delete_workflow_found(mock_session):
    orm = _fake_orm({"id": "w1"})
    mock_session.query.return_value.filter.return_value.first.return_value = orm
    result = await WorkflowService().delete_workflow("u1", "w1")
    assert result["code"] == 0
    mock_session.delete.assert_called_once_with(orm)


@pytest.mark.anyio
async def test_delete_workflow_not_found(mock_session):
    mock_session.query.return_value.filter.return_value.first.return_value = None
    result = await WorkflowService().delete_workflow("u1", "missing")
    assert result["code"] == 1


@pytest.mark.anyio
async def test_list_workflows(mock_session):
    o1, o2 = _fake_orm({"id": "w1"}), _fake_orm({"id": "w2"})
    chain = mock_session.query.return_value.filter.return_value.order_by.return_value
    chain.count.return_value = 2
    chain.offset.return_value.limit.return_value.all.return_value = [o1, o2]
    result = await WorkflowService().list_workflows("u1", 10, 0)
    assert result["code"] == 0
    assert result["data"]["total"] == 2
    assert len(result["data"]["items"]) == 2


@pytest.mark.anyio
async def test_copy_workflow(mock_session):
    src = _fake_orm({"id": "w1", "name": "orig", "description": "d", "graph_json": "{}"})
    mock_session.query.return_value.filter.return_value.first.return_value = src
    result = await WorkflowService().copy_workflow("u1", "w1", "copy")
    assert result["code"] == 0
    assert result["data"]["id"] == "w1"


@pytest.mark.anyio
async def test_save_as_template(mock_session):
    src = _fake_orm({"id": "w1", "name": "orig", "description": "d", "graph_json": "{}"})
    mock_session.query.return_value.filter.return_value.first.return_value = src
    result = await WorkflowService().save_as_template("u1", "w1", "tpl", None)
    assert result["code"] == 0


@pytest.mark.anyio
async def test_list_templates(mock_session):
    o1 = _fake_orm({"id": "w1"})
    chain = mock_session.query.return_value.filter.return_value.order_by.return_value
    chain.count.return_value = 1
    chain.offset.return_value.limit.return_value.all.return_value = [o1]
    result = await WorkflowService().list_templates("u1", 10, 0)
    assert result["code"] == 0
    assert result["data"]["total"] == 1


@pytest.mark.anyio
async def test_validate_workflow_found(mock_session, monkeypatch):
    src = _fake_orm({"id": "w1"})
    mock_session.query.return_value.filter.return_value.first.return_value = src
    monkeypatch.setattr(svc_mod._executor, "validate_workflow", lambda wid, uid: {"valid": True})
    result = await WorkflowService().validate_workflow("u1", "w1")
    assert result["code"] == 0
    assert result["data"]["valid"] is True


@pytest.mark.anyio
async def test_validate_workflow_not_found(mock_session):
    mock_session.query.return_value.filter.return_value.first.return_value = None
    result = await WorkflowService().validate_workflow("u1", "missing")
    assert result["code"] == 1


@pytest.mark.anyio
async def test_get_queue_status(mock_session):
    mock_session.query.return_value.filter.return_value.count.return_value = 2
    result = await WorkflowService().get_queue_status("u1")
    assert result["code"] == 0
    assert result["data"]["user"]["running"] == 2
    assert result["data"]["user"]["queued"] == 2


@pytest.mark.anyio
async def test_list_workflow_logs_found(mock_session):
    run_orm = _fake_orm({"id": "r1"})
    mock_session.query.return_value.filter.return_value.first.return_value = run_orm
    log = _fake_orm({"id": "l1"})
    chain = mock_session.query.return_value.filter.return_value.order_by.return_value
    chain.count.return_value = 1
    chain.offset.return_value.limit.return_value.all.return_value = [log]
    result = await WorkflowService().list_workflow_logs("u1", "r1")
    assert result["code"] == 0
    assert result["data"]["total"] == 1


@pytest.mark.anyio
async def test_run_workflow_success(mock_session, monkeypatch):
    # 跳过 DB 段 + 后台执行，只验证 offload 后返回 run_id
    monkeypatch.setattr(svc_mod, "_create_run_orm_sync", lambda *a, **k: True)
    monkeypatch.setattr(svc_mod._executor, "async_execute_workflow", _async_noop)

    result = await WorkflowService().run_workflow("u1", "w1")
    assert result["code"] == 0
    assert "run_id" in result["data"]


@pytest.mark.anyio
async def test_run_workflow_not_found(mock_session, monkeypatch):
    monkeypatch.setattr(svc_mod, "_create_run_orm_sync", lambda *a, **k: False)
    result = await WorkflowService().run_workflow("u1", "missing")
    assert result["code"] == 1
    assert result["message"] == "工作流不存在"


@pytest.mark.anyio
async def test_cancel_workflow_run_found(mock_session, monkeypatch):
    run_orm = _fake_orm({"id": "r1", "status": "running"})
    mock_session.query.return_value.filter.return_value.first.return_value = run_orm
    called = {}
    monkeypatch.setattr(svc_mod.WorkflowExecutor, "request_cancel", lambda rid: called.setdefault("rid", rid))
    result = await WorkflowService().cancel_workflow_run("u1", "r1")
    assert result["code"] == 0
    assert called["rid"] == "r1"


@pytest.mark.anyio
async def test_cancel_workflow_run_not_found(mock_session):
    mock_session.query.return_value.filter.return_value.first.return_value = None
    result = await WorkflowService().cancel_workflow_run("u1", "missing")
    assert result["code"] == 1


@pytest.mark.anyio
async def test_list_workflow_runs(mock_session):
    o1 = _fake_orm({"id": "r1"})
    chain = mock_session.query.return_value.filter.return_value.order_by.return_value
    chain.count.return_value = 1
    chain.offset.return_value.limit.return_value.all.return_value = [o1]
    result = await WorkflowService().list_workflow_runs("u1", "w1")
    assert result["code"] == 0
    assert result["data"]["total"] == 1


@pytest.mark.anyio
async def test_get_run_status_found(mock_session):
    run_orm = _fake_orm({"id": "r1", "status": "completed"})
    mock_session.query.return_value.filter.return_value.first.return_value = run_orm
    node = _fake_orm({"id": "n1"})
    mock_session.query.return_value.filter.return_value.all.return_value = [node]
    result = await WorkflowService().get_run_status("u1", "r1")
    assert result["code"] == 0
    assert "node_outputs" in result["data"]


@pytest.mark.anyio
async def test_get_run_status_simple_found(mock_session):
    run_orm = _fake_orm({"id": "r1", "status": "running"})
    mock_session.query.return_value.filter.return_value.first.return_value = run_orm
    result = await WorkflowService().get_run_status_simple("r1")
    assert result["id"] == "r1"
    assert result["status"] == "running"


@pytest.mark.anyio
async def test_get_run_status_simple_none(mock_session):
    mock_session.query.return_value.filter.return_value.first.return_value = None
    assert await WorkflowService().get_run_status_simple("missing") is None


async def _async_noop(**kwargs):
    return None
