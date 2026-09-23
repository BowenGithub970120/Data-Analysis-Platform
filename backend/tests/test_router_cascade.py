"""Test A — australia→mla 级联 pytest（守住修复点 ②）。

覆盖 2026-09-06 治理：
- router.fetch_source("australia") 创建 job 时 total 必须计为 2（父源 australia + 子源 mla）。
- router._fetch_single_background 在 australia 采集完成后，必须串行级联触发 mla 子源
  （await service.fetch_source_guarded("mla")）。

设计：不依赖真实网络抓取，用 monkeypatch 把底层 fetch / job manager / fire-and-forget
全部替换为本地 fake，直接断言级联触发与 job 计数。

注意：cattle_global 的 `api` 包把 `router` 这个名字绑定成了 APIRouter 实例，
会遮蔽同名的 `router.py` 子模块，因此用 sys.modules 取真实模块对象。
"""

from __future__ import annotations

import sys
import types
from unittest.mock import MagicMock

import pytest

# 确保 backend 包可导入（pytest 的 conftest 也会做，这里幂等兜底）
_PROJECT_ROOT = "C:/Users/Scarcity/Desktop/Data-analysis"
_SRC_PATH = "C:/Users/Scarcity/Desktop/Data-analysis/src"
for _p in (_PROJECT_ROOT, _SRC_PATH):
    if _p not in sys.path:
        sys.path.insert(0, _p)


import importlib

# 取真实模块对象（绕过 api 包对 router 名字的遮蔽）
R = importlib.import_module("backend.src.apps.crawler.cattle_global.api.router")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Fake 支撑对象
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class _FakeTask:
    """模拟 FetchTask：router 用到 status.value / rows_fetched / task_id /
    source_name / error_message。"""

    def __init__(self, source_name: str, status: str = "completed", rows_fetched: int = 7):
        self.source_name = source_name
        self.status = types.SimpleNamespace(value=status)
        self.rows_fetched = rows_fetched
        self.task_id = f"{source_name}:fake"
        self.error_message = None


class _FakeService:
    """记录 fetch_source_guarded 的调用，并返回成功态 FakeTask。"""

    def __init__(self) -> None:
        self.calls: list[tuple[str, bool]] = []

    async def fetch_source_guarded(self, source_name: str, *, full_refresh: bool = False):
        self.calls.append((source_name, full_refresh))
        return _FakeTask(source_name, status="completed", rows_fetched=7)


class _FakeJobManager:
    """记录 create_job / update_source，规避真实 JobManager 的 DB 依赖。"""

    def __init__(self) -> None:
        self.created: list[dict] = []
        self.updates: list[tuple[str, str]] = []

    async def is_any_running(self, kind=None):
        return (False, None)

    async def create_job(self, total: int = 1, kind: str = "fetch_single"):
        self.created.append({"total": total, "kind": kind})
        return types.SimpleNamespace(job_id="job-fake")

    async def update_source(self, job_id, source_name: str, status: str, message: str = ""):
        self.updates.append((source_name, status))

    async def get_job(self, job_id):
        return None  # finally 分支会据此跳过 mark_completed

    async def mark_completed(self, job_id, succeeded: int = 0, failed: int = 0, skipped: int = 0):
        pass


def _noop_fire_and_forget(coro, name: str | None = None) -> None:
    """替换 _fire_and_forget：不真正执行后台协程，并 close 掉以免
    "coroutine never awaited" 警告。"""
    if hasattr(coro, "close"):
        coro.close()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Part 1：fetch_source("australia") 的 job total 必须为 2
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.asyncio
async def test_fetch_source_australia_total_is_two(monkeypatch):
    """australia 父子级联 → job total 计为 2（父源 + mla 子源）。"""
    fake_service = object()
    fake_jm = _FakeJobManager()
    fake_db = MagicMock()

    monkeypatch.setattr(R, "_build_service", lambda session: fake_service)
    monkeypatch.setattr(R, "get_job_manager", lambda: fake_jm)
    monkeypatch.setattr(R, "_fire_and_forget", _noop_fire_and_forget)

    resp = await R.fetch_source("australia", None, fake_db)

    assert resp["status"] == "started"
    assert resp["sourceName"] == "australia"
    # 关键断言：australia 的 job 必须计 2 个源
    assert fake_jm.created, "fetch_source 未创建 job"
    assert fake_jm.created[0]["total"] == 2, (
        f"australia job total 应为 2（父源+mla），实际 {fake_jm.created[0]['total']}"
    )


@pytest.mark.asyncio
async def test_fetch_source_non_australia_total_is_one(monkeypatch):
    """非 australia 源（如 argentina）job total 仍为 1（对照组）。"""
    fake_jm = _FakeJobManager()
    fake_db = MagicMock()

    monkeypatch.setattr(R, "_build_service", lambda session: object())
    monkeypatch.setattr(R, "get_job_manager", lambda: fake_jm)
    monkeypatch.setattr(R, "_fire_and_forget", _noop_fire_and_forget)

    await R.fetch_source("argentina", None, fake_db)

    assert fake_jm.created[0]["total"] == 1


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Part 2：_fetch_single_background 必须级联触发 mla 子源
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.asyncio
async def test_australia_cascades_to_mla(monkeypatch):
    """australia 采集完成后，必须串行级联触发 mla 子源（修复点 ② 核心守卫）。"""
    svc = _FakeService()
    jm = _FakeJobManager()
    monkeypatch.setattr(R, "get_job_manager", lambda: jm)

    await R._fetch_single_background("australia", False, svc, "job-australia")

    # 父源自身先被采集
    assert ("australia", False) in svc.calls, "australia 自身未被采集"
    # 关键断言：mla 子源被级联触发
    assert ("mla", False) in svc.calls, "australia 完成后未级联触发 mla 子源"
    # 级联用串行 await（同一调用序列），mla 必须在 australia 之后
    idx_australia = svc.calls.index(("australia", False))
    idx_mla = svc.calls.index(("mla", False))
    assert idx_mla > idx_australia, "mla 必须串行在 australia 之后触发"
    # job 状态被上报：australia 与 mla 各一条 update_source
    updated_sources = {s for s, _ in jm.updates}
    assert "australia" in updated_sources
    assert "mla" in updated_sources


@pytest.mark.asyncio
async def test_non_australia_does_not_cascade_to_mla(monkeypatch):
    """对照组：非 australia 源不应触发 mla 级联。"""
    svc = _FakeService()
    jm = _FakeJobManager()
    monkeypatch.setattr(R, "get_job_manager", lambda: jm)

    await R._fetch_single_background("argentina", False, svc, "job-argentina")

    assert ("argentina", False) in svc.calls
    assert all(name != "mla" for name, _ in svc.calls), "非 australia 源不应级联 mla"
