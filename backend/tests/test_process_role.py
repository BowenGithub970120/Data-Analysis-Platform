"""J01 PROCESS_ROLE 进程角色开关测试。

语义与 db_conn_mode 的 MUST-01 裁定同构：大小写敏感、未设(None)≠设空("")、
非法值响亮降级不阻断。核心性质：
- 默认（未设）= all，**逐行等价于现状**（lifespan 内调度器照起）；
- 角色 api → lifespan 跳过调度器（should_start_scheduler_in_api == False）；
- 解析一次冻结；/health 两处同源暴露。
"""

from __future__ import annotations

import logging

import pytest

from backend.src.shared.core.process_role import (
    ALL,
    API,
    DEFAULT_ROLE,
    ENV_KEY,
    describe,
    get_role,
    parse_role,
    raw_role,
    reset_state_for_tests,
    resolve,
    should_start_scheduler_in_api,
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.delenv(ENV_KEY, raising=False)
    reset_state_for_tests()
    yield
    reset_state_for_tests()


class TestParseRole:
    """纯函数表驱动。"""

    def test_none_means_default_and_valid(self):
        assert parse_role(None) == (ALL, True)

    @pytest.mark.parametrize("raw", ["all", "api", "scheduler", "worker"])
    def test_exact_tokens_valid(self, raw):
        assert parse_role(raw) == (raw, True)

    @pytest.mark.parametrize("raw", ["", "  ", "API", "All", "WORKER", "worker ", "1", "true", "bogus"])
    def test_everything_else_invalid(self, raw):
        """大小写敏感；显式设空是配置事故；无别名无 trim。"""
        assert parse_role(raw) == (DEFAULT_ROLE, False)

    def test_raw_role_preserves_none_vs_empty(self, monkeypatch):
        monkeypatch.delenv(ENV_KEY, raising=False)
        assert raw_role() is None  # 未设
        monkeypatch.setenv(ENV_KEY, "")
        assert raw_role() == ""  # 显式设空 —— 两者必须可区分


class TestResolve:
    def test_default_is_all_and_frozen(self, monkeypatch):
        assert resolve() == ALL
        # 运行中改 env 不影响生效角色（冻结）
        monkeypatch.setenv(ENV_KEY, "api")
        assert get_role() == ALL
        assert describe()["resolved"] is True

    def test_api_role_resolves(self, monkeypatch):
        monkeypatch.setenv(ENV_KEY, "api")
        assert resolve() == API

    def test_invalid_value_loud_but_not_fatal(self, monkeypatch, caplog):
        monkeypatch.setenv(ENV_KEY, "Bogus")
        with caplog.at_level(logging.ERROR, logger="backend.src.shared.core.process_role"):
            assert resolve() == ALL  # 回落默认
        errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
        assert errors, "非法取值必须 ERROR 响亮"
        assert "Bogus" in errors[0].getMessage()
        d = describe()
        assert d["valid"] is False and d["role"] == ALL

    def test_empty_string_is_invalid_not_default(self, monkeypatch):
        """None（未设）静默合法；""（显式设空）必须报 ERROR —— 两者语义不同。"""
        monkeypatch.setenv(ENV_KEY, "")
        assert resolve() == ALL and describe()["valid"] is False


class TestSchedulerGating:
    def test_all_starts_scheduler_in_api(self):
        assert should_start_scheduler_in_api(ALL) is True

    def test_api_role_skips_in_process_scheduler(self):
        assert should_start_scheduler_in_api(API) is False

    def test_gating_uses_frozen_role(self, monkeypatch):
        monkeypatch.setenv(ENV_KEY, "api")
        resolve()
        assert should_start_scheduler_in_api() is False  # 不传参也读冻结值


class TestEntrypointsImportable:
    """三个 python -m 入口必须可导入且暴露 main()（壳的最低要求：进程照起）。"""

    @pytest.mark.parametrize("mod", ["backend.api_main", "backend.scheduler_main", "backend.worker_main"])
    def test_main_exists(self, mod):
        import importlib

        m = importlib.import_module(mod)
        assert callable(getattr(m, "main", None)), f"{mod} 缺 main()"
