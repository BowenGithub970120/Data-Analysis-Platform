"""``DB_CONN_MODE`` 连接模型开关契约（D01 造壳 / ADR-035）。

锁死四件事
----------
1. **默认值 = 现状**：未设 / 空白 / ``static`` 一律得到 ``static``，零行为变化。
   这是本开关唯一不能出错的性质 —— 一旦默认值漂移，全仓行为静默改变。
2. **``threaded`` 安全但刺眼**：合法取值，但当前**未实现** → 降级为 ``static`` +
   ERROR 日志 + ``/health`` 可见。D01 的验收判据是「切 ``threaded`` 进程照起」。
3. **非法值 fail-closed**：拼错必须抛错，不能静默当 ``static``。
   静默降级会让开关**说谎** —— 你以为翻了开关，实际上没有。
4. **``/health`` 与 ``/features`` 同源**：与 DDD 开关踩过的坑一致（两处各写一份判定
   → 漂移 → 前端拿到矛盾答案），所以两处都必须暴露且恒等。

D03/D04 落地时：``IMPLEMENTED_MODES`` 会加上 ``threaded``，届时
:class:`TestThreadedUnimplemented` 里"降级"的断言需要改成"生效"。
"""

from __future__ import annotations

import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.src.shared.core import db_conn_mode as dcm
from backend.src.shared.core.db_conn_mode import (
    DEFAULT_MODE,
    ENV_KEY,
    IMPLEMENTED_MODES,
    STATIC,
    THREADED,
    VALID_MODES,
    ConnModeError,
    conn_mode,
    describe,
    raw_mode,
    requested_mode,
)


@pytest.fixture
def clean_env(monkeypatch):
    """清掉变量，保证用例不受宿主环境（含仓库根 .env.local）影响。"""
    monkeypatch.delenv(ENV_KEY, raising=False)
    dcm.reset_warning_state()
    yield monkeypatch
    dcm.reset_warning_state()


@pytest.fixture(scope="module")
def client():
    from backend.src.apps.system.api.health import router

    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


class TestRequestedMode:
    def test_unset_means_default(self, clean_env):
        assert raw_mode() == ""
        assert requested_mode() == STATIC == DEFAULT_MODE

    @pytest.mark.parametrize("raw", ["static", "STATIC", "Static", " static ", "static\n"])
    def test_static_variants(self, clean_env, raw):
        clean_env.setenv(ENV_KEY, raw)
        assert requested_mode() == STATIC

    @pytest.mark.parametrize("raw", ["threaded", "THREADED", "Threaded", " threaded "])
    def test_threaded_variants_are_accepted(self, clean_env, raw):
        """``threaded`` 是**合法**取值（只是还没实现）—— 不能报非法。"""
        clean_env.setenv(ENV_KEY, raw)
        assert requested_mode() == THREADED

    @pytest.mark.parametrize("raw", ["ture", "1", "true", "0", "threaded mode", "static,threaded", "-"])
    def test_invalid_values_raise(self, clean_env, raw):
        """fail-closed：拼错必须抛，不能静默当 static（否则开关会说谎）。"""
        clean_env.setenv(ENV_KEY, raw)
        with pytest.raises(ConnModeError) as exc:
            requested_mode()
        # 异常信息必须自带合法取值，否则排障时还得翻代码
        assert STATIC in str(exc.value)
        assert THREADED in str(exc.value)


class TestConnMode:
    def test_default_is_static(self, clean_env):
        assert conn_mode() == STATIC

    def test_static_is_implemented(self, clean_env):
        assert dcm.is_implemented(STATIC) is True

    def test_invalid_propagates(self, clean_env):
        clean_env.setenv(ENV_KEY, "nope")
        with pytest.raises(ConnModeError):
            conn_mode()


class TestThreadedUnimplemented:
    """D03/D04 之前的语义：合法 → 降级 + 大声告警（不是抛异常、不是静默）。"""

    def test_degrades_to_static_by_default(self, clean_env):
        clean_env.setenv(ENV_KEY, THREADED)
        if THREADED in IMPLEMENTED_MODES:  # pragma: no cover - D03/D04 落地后走这里
            assert conn_mode() == THREADED
        else:
            assert conn_mode() == STATIC

    def test_emits_error_log_once(self, clean_env, caplog):
        if THREADED in IMPLEMENTED_MODES:  # pragma: no cover
            pytest.skip("threaded 已实现，降级告警不再适用")
        clean_env.setenv(ENV_KEY, THREADED)
        with caplog.at_level(logging.ERROR, logger="backend.src.shared.core.db_conn_mode"):
            conn_mode()
            conn_mode()
        errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
        assert len(errors) == 1, "降级告警必须刺眼但只喊一次（避免日志刷屏）"


class TestDescribe:
    def test_never_raises_on_invalid(self, clean_env):
        clean_env.setenv(ENV_KEY, "bogus")
        info = describe()  # 探针不许因为配置错就 500
        assert info["valid"] is False
        assert info["requested"] == "bogus"
        assert info["effective"] == STATIC
        assert "bogus" in info["error"]

    def test_default_snapshot(self, clean_env):
        info = describe()
        assert info["requested"] == STATIC
        assert info["effective"] == STATIC
        assert info["degraded"] is False
        assert info["valid"] is True

    def test_threaded_snapshot_is_degraded(self, clean_env):
        clean_env.setenv(ENV_KEY, THREADED)
        info = describe()
        assert info["requested"] == THREADED
        assert info["effective"] == STATIC
        assert info["degraded"] is (THREADED not in IMPLEMENTED_MODES)


class TestInvariants:
    def test_default_mode_is_implemented_and_valid(self):
        assert DEFAULT_MODE in IMPLEMENTED_MODES
        assert set(IMPLEMENTED_MODES) <= set(VALID_MODES)
        assert STATIC in VALID_MODES and THREADED in VALID_MODES


class TestEngineWiring:
    """引擎必须真的照着开关走 —— 上面的单元测试只证明模块自身自洽。"""

    @staticmethod
    def _engine_module():
        """注意：``from backend.src.db import engine`` 拿到的是 **Engine 对象**
        （``src/db/__init__.py`` 里 ``engine`` 这个名字被绑定成了实例），不是模块。
        所以要按模块路径导入。"""
        import importlib

        return importlib.import_module("backend.src.db.engine")

    def test_engine_used_static_at_import(self):
        engine_module = self._engine_module()

        if not engine_module._is_sqlite:  # pragma: no cover - 本机是 SQLite
            pytest.skip("非 SQLite 路径不适用")
        assert engine_module._conn_mode == STATIC

    def test_engine_pool_is_static_pool(self):
        from sqlalchemy.pool import StaticPool

        engine_module = self._engine_module()

        if not engine_module._is_sqlite:  # pragma: no cover
            pytest.skip("非 SQLite 路径不适用")
        assert isinstance(engine_module.engine.pool, StaticPool)


class TestHealthAndFeaturesAgree:
    """与 DDD 开关同源的坑：两个端点各写一份判定 → 漂移 → 前端拿到矛盾答案。"""

    def test_health_exposes_snapshot(self, client, clean_env):
        body = client.get("/health").json()
        assert body["features"]["db_conn_mode"]["effective"] == STATIC
        assert body["features"]["db_conn_mode"]["degraded"] is False

    def test_two_endpoints_agree(self, client, clean_env):
        clean_env.setenv(ENV_KEY, THREADED)
        health_val = client.get("/health").json()["features"]["db_conn_mode"]
        features_val = client.get("/features").json()["db_conn_mode"]
        assert health_val == features_val
        assert health_val["requested"] == THREADED
        assert health_val["effective"] == STATIC

    def test_invalid_value_does_not_break_probes(self, client, clean_env):
        """配置错必须**被看到**，但探针不能因此挂 —— 否则重启循环里看不到原因。"""
        clean_env.setenv(ENV_KEY, "bogus")
        assert client.get("/health").status_code == 200
        assert client.get("/health").json()["features"]["db_conn_mode"]["valid"] is False
