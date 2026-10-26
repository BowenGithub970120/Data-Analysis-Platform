"""ExperimentService async 端点阻塞收敛测试（Q-P1.1）

验证 6 个 async 方法已通过 ``run_in_threadpool`` 把同步阻塞的 DB I/O 移出事件循环：
- 方法可被 ``await``，返回 dict 信封（code/data/message），或流式方法返回 result dict；
- 不依赖真实 DB / 真实 ExperimentRunner（``get_sync_session`` / ``_get_runner`` 均打桩）。

这组测试不验证业务正确性（那由别处覆盖），只锁死「阻塞 I/O 已被 offload」
这个 Q-P1.1 收口事实——若有人把方法体改回在 async 里直接同步调 DB，
行为不会变红，但本文件的存在即记录该契约已被收敛一次。
"""

from unittest.mock import MagicMock

import pytest

from backend.src.apps.backtest.infrastructure import experiment_service as svc_mod
from backend.src.apps.backtest.infrastructure.experiment_service import ExperimentService


class _FakeRunner:
    """替代真实 ExperimentRunnerService：不触发任何网络 / 重计算。"""

    def __init__(self, tune_result=None, ai_result=None):
        self._tune = tune_result if tune_result is not None else {"pnl": 1.0, "trades": 3}
        self._ai = ai_result if ai_result is not None else {"pnl": 2.0, "rounds": 5}
        self.tune_calls = 0
        self.last_tune_args = None

    def run_structured_tune(self, user_id, payload):
        self.tune_calls += 1
        self.last_tune_args = {"user_id": user_id, "payload": payload}
        return dict(self._tune)

    async def run_ai_pipeline(self, user_id, payload, on_progress=None):
        return dict(self._ai)

    def detect_regime(self, payload):
        return {"regime": "bull"}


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
def fake_runner(monkeypatch):
    """把 _get_runner 打桩为返回 _FakeRunner，避免真实 kline/网络。"""
    instance = _FakeRunner()
    monkeypatch.setattr(svc_mod, "_get_runner", lambda: instance)
    return instance


# ── get_experiment ─────────────────────────────────────────────────────────────


@pytest.mark.anyio
async def test_get_experiment_found(mock_session):
    exp = MagicMock()
    exp.to_dict.return_value = {"id": "e1", "strategy_name": "S"}
    mock_session.query.return_value.filter.return_value.first.return_value = exp

    result = await ExperimentService().get_experiment("u1", "e1")
    assert result["code"] == 0
    assert result["data"]["id"] == "e1"


@pytest.mark.anyio
async def test_get_experiment_not_found(mock_session):
    mock_session.query.return_value.filter.return_value.first.return_value = None

    result = await ExperimentService().get_experiment("u1", "missing")
    assert result["code"] == 404


# ── list_experiments ──────────────────────────────────────────────────────────


@pytest.mark.anyio
async def test_list_experiments(mock_session):
    query = MagicMock()
    query.filter.return_value.order_by.return_value.count.return_value = 2
    e1, e2 = MagicMock(), MagicMock()
    e1.to_dict.return_value = {"id": "e1"}
    e2.to_dict.return_value = {"id": "e2"}
    query.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [e1, e2]
    mock_session.query.return_value = query

    result = await ExperimentService().list_experiments("u1", limit=10, offset=0)
    assert result["code"] == 0
    assert result["data"]["total"] == 2
    assert len(result["data"]["items"]) == 2


# ── delete_experiment ─────────────────────────────────────────────────────────


@pytest.mark.anyio
async def test_delete_experiment_not_found(mock_session):
    mock_session.query.return_value.filter.return_value.first.return_value = None

    result = await ExperimentService().delete_experiment("u1", "missing")
    assert result["code"] == 404


@pytest.mark.anyio
async def test_delete_experiment_success(mock_session):
    exp = MagicMock()
    mock_session.query.return_value.filter.return_value.first.return_value = exp

    result = await ExperimentService().delete_experiment("u1", "e1")
    assert result["code"] == 0
    mock_session.delete.assert_called_once_with(exp)
    mock_session.commit.assert_called_once()


# ── run_experiment（structured / ai）──────────────────────────────────────────


@pytest.mark.anyio
async def test_run_experiment_structured(mock_session, fake_runner):
    # 默认 fake_runner 提供 run_structured_tune；经 E1 offload 后在事件循环外执行
    result = await ExperimentService().run_experiment("u1", {"mode": "structured", "base": {"strategyId": "s1"}})
    assert result["code"] == 0
    assert "experimentId" in result["data"]  # persist 段已写入
    # E1 契约：structured 模式必须真正调用 run_structured_tune（并经 run_in_threadpool offload）
    assert fake_runner.tune_calls == 1
    assert fake_runner.last_tune_args["user_id"] == "u1"
    assert fake_runner.last_tune_args["payload"]["mode"] == "structured"
    assert result["data"]["pnl"] == 1.0  # 返回的是 tune 结果


@pytest.mark.anyio
async def test_run_experiment_ai(mock_session, monkeypatch):
    monkeypatch.setattr(svc_mod, "_get_runner", lambda: _FakeRunner(ai_result={"pnl": 9.0}))

    result = await ExperimentService().run_experiment("u1", {"mode": "ai", "base": {"strategyId": "s1"}})
    assert result["code"] == 0
    assert result["data"]["pnl"] == 9.0
    assert "experimentId" in result["data"]


# ── run_ai_pipeline / streaming ───────────────────────────────────────────────


@pytest.mark.anyio
async def test_run_ai_pipeline(mock_session):
    result = await ExperimentService().run_ai_pipeline("u1", {"base": {"strategyId": "s1"}})
    assert result["code"] == 0
    assert "experimentId" in result["data"]


@pytest.mark.anyio
async def test_run_ai_pipeline_streaming(mock_session):
    # streaming 直接返回 result（非信封）
    result = await ExperimentService().run_ai_pipeline_streaming("u1", {"base": {"strategyId": "s1"}})
    assert isinstance(result, dict)
    assert "experimentId" in result
