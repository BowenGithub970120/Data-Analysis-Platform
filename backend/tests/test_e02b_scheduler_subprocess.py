"""E02b/02c：cattle_global 每日全量采集改为 subprocess 调独立采集入口（2026-09-26）。

E02b（调度器改 subprocess）：原先 ``_cattle_global_daily_fetch`` 直接在本进程内调
``FetchAllHandler.handle_async``，采集与 API 进程耦合。现在改为通过
``asyncio.create_subprocess_exec`` 拉起 ``python -m backend.src.apps.crawler.cattle_global``
（E02a 造壳的独立采集入口），API 进程只负责拉起 + 读返回码 + 记日志。

本测试覆盖两类契约（与 test_logs_retention_scheduler.py 同一思路）：

1. **注册语义**：必须在 APScheduler 里可见、02:00 触发、带 misfire/coalesce。
2. **命令拼装**：真正拉起的命令必须是 ``<py> -m backend.src.apps.crawler.cattle_global``，
   拼错就从「全量采集」变成别的东西（例如漏了 ``-m`` 模块路径就跑不起来）。
3. **失败隔离**：子进程非零退出 / 解释器缺失都只能记日志，不能让异常冒泡掀掉调度器。
"""

from __future__ import annotations

import sys

import pytest

from backend.src.bootstrap.scheduler_init import init_cattle_global_scheduler


@pytest.fixture
def enable_cg_scheduler(monkeypatch):
    """让 init_cattle_global_scheduler 认为 cattle_global 已启用，以验证注册语义。

    真实 config.json 的 cattle_global.enabled=false，2026-09-27 收口后该路径会跳过
    注册；本 fixture 仅用于测试"启用时作业拼装正确"，不影响生产配置。
    """
    monkeypatch.setattr(
        "backend.src.apps.business_crawler.infrastructure.config.load_config",
        lambda: {"cattle_global": {"enabled": True}},
    )


class _FakeAPScheduler:
    """APScheduler 最小替身（签名跟随真实 add_job，否则注册会被 except 静默吞掉）。"""

    def __init__(self) -> None:
        self.jobs: list[dict] = []

    def add_job(  # noqa: A002
        self,
        func,
        trigger=None,
        id=None,  # noqa: A002
        name=None,
        replace_existing=None,
        misfire_grace_time=None,
        coalesce=None,
    ) -> None:
        self.jobs.append(
            {
                "func": func,
                "trigger": trigger,
                "id": id,
                "name": name,
                "replace_existing": replace_existing,
                "misfire_grace_time": misfire_grace_time,
                "coalesce": coalesce,
            }
        )


class _FakeEngine:
    def __init__(self) -> None:
        self._scheduler = _FakeAPScheduler()


@pytest.fixture
def engine() -> _FakeEngine:
    return _FakeEngine()


class TestRegistration:
    @pytest.mark.usefixtures("enable_cg_scheduler")
    def test_registers_daily_fetch_job(self, engine):
        init_cattle_global_scheduler(engine)
        assert len(engine._scheduler.jobs) == 1
        job = engine._scheduler.jobs[0]
        assert job["id"] == "cattle_global_daily_fetch"
        assert job["replace_existing"] is True
        assert job["name"] == "Cattle Global 每日全量采集"

    @pytest.mark.usefixtures("enable_cg_scheduler")
    def test_trigger_is_0200(self, engine):
        """必须错开 03:00 新鲜度扫描与 04:00 日志清理窗口。"""
        init_cattle_global_scheduler(engine)
        trigger = engine._scheduler.jobs[0]["trigger"]
        fields = {f.name: str(f) for f in trigger.fields}
        assert fields["hour"] == "2"
        assert fields["minute"] == "0"

    @pytest.mark.usefixtures("enable_cg_scheduler")
    def test_has_misfire_and_coalesce(self, engine):
        """02:00 进程没开就直接丢弃且永不补跑 —— 必须带 misfire + coalesce。"""
        init_cattle_global_scheduler(engine)
        job = engine._scheduler.jobs[0]
        assert job["misfire_grace_time"] == 3600, "缺少 misfire_grace_time，错过触发点后不会补跑"
        assert job["coalesce"] is True, "缺少 coalesce，多次积压会重复执行"


class TestEnabledGate:
    """2026-09-27 收口：enabled 门控必须真正尊重 config.cattle_global.enabled。"""

    def test_disabled_skips_registration(self, engine):
        """config.cattle_global.enabled=false（真实默认值）时不应注册任何作业。"""
        init_cattle_global_scheduler(engine)
        assert engine._scheduler.jobs == [], "disabled 时仍注册了作业，门控未生效"

    @pytest.mark.usefixtures("enable_cg_scheduler")
    def test_enabled_registers(self, engine):
        init_cattle_global_scheduler(engine)
        assert len(engine._scheduler.jobs) == 1


@pytest.mark.usefixtures("enable_cg_scheduler")
class TestJobCommand:
    """真正拉起的命令必须是 ``<py> -m backend.src.apps.crawler.cattle_global``。"""

    @staticmethod
    def _patch_subprocess(monkeypatch, sink: dict, returncode: int = 0):
        class _Proc:
            def __init__(self) -> None:
                self.returncode = returncode

            async def communicate(self):
                return (b"", None)

        async def fake_exec(*cmd, **kwargs):
            sink["cmd"] = list(cmd)
            return _Proc()

        monkeypatch.setattr("asyncio.create_subprocess_exec", fake_exec)

    @pytest.mark.asyncio
    async def test_spawns_collection_entrypoint(self, engine, monkeypatch):
        """E02b：调度器必须指向 E02a 造壳的独立采集入口。"""
        sink: dict = {}
        self._patch_subprocess(monkeypatch, sink)
        init_cattle_global_scheduler(engine)
        await engine._scheduler.jobs[0]["func"]()

        cmd = sink["cmd"]
        assert cmd[0] == sys.executable, f"解释器应为 sys.executable，实际 {cmd[0]}"
        assert cmd[1:3] == ["-m", "backend.src.apps.crawler.cattle_global"], f"应调独立采集入口，实际 {cmd}"
        # 不带 --sources / --full-refresh => 全量采集（与旧进程内 path 一致）
        assert "--sources" not in cmd
        assert "--full-refresh" not in cmd

    @pytest.mark.asyncio
    async def test_nonzero_exit_logs_only(self, engine, monkeypatch):
        """子进程失败必须只记日志，不能让异常冒泡掀掉调度器。"""
        sink: dict = {}
        self._patch_subprocess(monkeypatch, sink, returncode=1)
        init_cattle_global_scheduler(engine)
        await engine._scheduler.jobs[0]["func"]()  # 不应抛异常

    @pytest.mark.asyncio
    async def test_interpreter_missing_logs_only(self, engine, monkeypatch):
        """解释器缺失（FileNotFoundError）必须只记日志，不冒泡。"""

        async def fake_exec(*cmd, **kwargs):
            raise FileNotFoundError(cmd[0])

        monkeypatch.setattr("asyncio.create_subprocess_exec", fake_exec)
        init_cattle_global_scheduler(engine)
        await engine._scheduler.jobs[0]["func"]()  # 不应抛异常
