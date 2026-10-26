"""logs.db 保留期清理的调度注册契约（2026-09-24）。

这一个任务同时踩了两类坑，所以值得单独立测试：

1. **注册语义**：必须在 APScheduler 里可见、可用环境变量关掉。
   关掉的能力是运维底线 —— 出问题时得能一句话停掉「自动删日志」。
2. **命令拼装**：真正执行的命令由 ``--apply --vacuum`` + 可选环境变量拼成，
   拼错一个参数就从「清理」变成别的东西（例如漏了 ``--apply`` 就变成空跑，
   看起来成功但什么都没做）。
"""

from __future__ import annotations

import pytest

from backend.src.bootstrap.scheduler_init import (
    LOGS_RETENTION_DAYS_ENV,
    LOGS_RETENTION_ENABLED_ENV,
    LOGS_RETENTION_KEEP_BACKUPS_ENV,
    init_logs_retention_scheduler,
)
from backend.src.shared.core.config import settings


class _FakeAPScheduler:
    """APScheduler 最小替身。

    ⚠️ 签名必须跟随真实 APScheduler.add_job：真实 API 接受 misfire_grace_time /
    coalesce，本替身若缺这两个参数，生产代码一加参数就会 TypeError 并把
    注册静默吞掉（scheduler_init 用 except Exception 兜底），测试表面报"没注册"、
    实际是替身不兼容。2026-09-25 A07 就是被这个替身拦下的。
    """

    def __init__(self) -> None:
        self.jobs: list[dict] = []

    def add_job(  # noqa: A002
        self,
        func,
        trigger=None,
        id=None,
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


@pytest.fixture
def clean_env(monkeypatch):
    for key in (LOGS_RETENTION_ENABLED_ENV, LOGS_RETENTION_DAYS_ENV, LOGS_RETENTION_KEEP_BACKUPS_ENV):
        monkeypatch.delenv(key, raising=False)
    return monkeypatch


class TestRegistration:
    def test_registers_weekly_job_by_default(self, clean_env, engine):
        init_logs_retention_scheduler(engine)
        assert len(engine._scheduler.jobs) == 1
        job = engine._scheduler.jobs[0]
        assert job["id"] == "logs_retention_weekly"
        assert job["replace_existing"] is True

    def test_has_misfire_and_coalesce(self, clean_env, engine):
        """A07：本任务固定在周日 04:00，进程没开就会被 APScheduler 直接丢弃且永不补跑。

        必须带 misfire_grace_time + coalesce，否则"以为有定时清理、实际从未跑过"。
        """
        init_logs_retention_scheduler(engine)
        job = engine._scheduler.jobs[0]
        assert job["misfire_grace_time"] == 3600, "缺少 misfire_grace_time，错过触发点后不会补跑"
        assert job["coalesce"] is True, "缺少 coalesce，多次积压会重复执行"

    def test_trigger_is_sunday_0400(self, clean_env, engine):
        """必须错开 02:00 全量采集与 03:00 新鲜度扫描。"""
        init_logs_retention_scheduler(engine)
        trigger = engine._scheduler.jobs[0]["trigger"]
        fields = {f.name: str(f) for f in trigger.fields}
        assert fields["day_of_week"] == "sun"
        assert fields["hour"] == "4"
        assert fields["minute"] == "0"

    def test_can_be_disabled(self, clean_env, engine, monkeypatch):
        """运维底线：一句话停掉「自动删日志」。

        settings 单例在导入期固化（pydantic，env 字符串在实例化时解析为 bool），
        运行期 setenv 不生效——按项目已知陷阱 patch 属性注入。
        """
        monkeypatch.setattr(settings, "LOGS_RETENTION_ENABLED", False)
        init_logs_retention_scheduler(engine)
        assert engine._scheduler.jobs == []

    def test_enabled_when_flag_true(self, clean_env, engine, monkeypatch):
        monkeypatch.setattr(settings, "LOGS_RETENTION_ENABLED", True)
        init_logs_retention_scheduler(engine)
        assert len(engine._scheduler.jobs) == 1


class TestJobCommand:
    """真正执行的命令必须带 ``--apply --vacuum``，否则任务会「假成功」。"""

    @staticmethod
    def _patch_subprocess(monkeypatch, sink: dict):
        class _Proc:
            returncode = 0

            async def communicate(self):
                return (b"done", None)

        async def fake_exec(*cmd, **kwargs):
            sink["cmd"] = list(cmd)
            return _Proc()

        monkeypatch.setattr("asyncio.create_subprocess_exec", fake_exec)

    @pytest.mark.asyncio
    async def test_runs_prune_script_with_apply_and_vacuum(self, clean_env, engine, monkeypatch):
        sink: dict = {}
        self._patch_subprocess(monkeypatch, sink)
        init_logs_retention_scheduler(engine)
        await engine._scheduler.jobs[0]["func"]()

        cmd = sink["cmd"]
        assert cmd[1].endswith("prune_logs.py"), f"应执行 prune_logs.py，实际 {cmd[1]}"
        assert "--apply" in cmd
        assert "--vacuum" in cmd

    @pytest.mark.asyncio
    async def test_env_overrides_are_forwarded(self, clean_env, engine, monkeypatch):
        sink: dict = {}
        self._patch_subprocess(monkeypatch, sink)
        # settings 单例导入期固化（pydantic，env 在实例化时解析为 int|None）——patch 属性注入
        monkeypatch.setattr(settings, "LOGS_RETENTION_DAYS", 45)
        monkeypatch.setattr(settings, "LOGS_RETENTION_KEEP_BACKUPS", 2)
        init_logs_retention_scheduler(engine)
        await engine._scheduler.jobs[0]["func"]()

        cmd = sink["cmd"]
        assert cmd[cmd.index("--days") : cmd.index("--days") + 2] == ["--days", "45"]
        assert cmd[cmd.index("--keep-backups") : cmd.index("--keep-backups") + 2] == ["--keep-backups", "2"]

    @pytest.mark.asyncio
    async def test_no_override_flags_when_env_absent(self, clean_env, engine, monkeypatch):
        sink: dict = {}
        self._patch_subprocess(monkeypatch, sink)
        init_logs_retention_scheduler(engine)
        await engine._scheduler.jobs[0]["func"]()

        cmd = sink["cmd"]
        assert "--days" not in cmd
        assert "--keep-backups" not in cmd

    @pytest.mark.asyncio
    async def test_nonzero_exit_does_not_raise(self, clean_env, engine, monkeypatch):
        """子进程失败必须只记日志，不能让异常冒泡掀掉调度器。"""

        class _Proc:
            returncode = 1

            async def communicate(self):
                return (b"boom", None)

        async def fake_exec(*cmd, **kwargs):
            return _Proc()

        monkeypatch.setattr("asyncio.create_subprocess_exec", fake_exec)
        init_logs_retention_scheduler(engine)
        await engine._scheduler.jobs[0]["func"]()  # 不应抛异常
