"""``DB_CONN_MODE`` 连接模型开关契约（D01 造壳 / ADR-035）。

锁死五件事
----------
1. **默认值 = 现状**：未设 / 空白 / ``static`` 一律得到 ``static``，零行为变化。
   这是本开关唯一不能出错的性质 —— 一旦默认值漂移，全仓行为静默改变。
2. **``threaded`` 安全但刺眼**：合法取值但当前未实现 → 降级为 ``static`` +
   ERROR 日志 + ``db_conn_mode_degraded`` 指标 + ``/health`` 可见（D01 的判据是"进程照起"）。
3. **非法值响亮降级**：配错**不中止启动**（与 STRICT_BOOT/EVENTBUS_STRICT 成例一致），
   但必须同时留下三处信号：ERROR 日志 + ``db_conn_mode_invalid_total`` + ``/health.valid=false``。
   静默降级会让开关**说谎**（你以为翻了开关，其实没有），这是回滚开关最不能有的性质。
4. **启动期解析一次并冻结**：运行中改 env 不应改变生效模式（否则"跑在哪个模式"是薛定谔）。
5. **``/health`` 与 ``/features`` 同源**：与 DDD 开关踩过的坑一致（两处各写一份判定
   → 漂移 → 前端拿到矛盾答案）。

``parse_conn_mode`` 是**纯函数**：全部取值分支都用它测，不依赖 setenv 往返（MUST-05）。

D03/D04 落地时：``IMPLEMENTED_MODES`` 会加上 ``threaded``，届时
:class:`TestThreadedUnimplemented` 里"降级"的断言需要改成"生效"。
"""

from __future__ import annotations

import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

from backend.src.shared.core import db_conn_mode as dcm
from backend.src.shared.core.db_conn_mode import (
    DEFAULT_MODE,
    ENV_KEY,
    IMPLEMENTED_MODES,
    REASON_UNKNOWN_TOKEN,
    STATIC,
    THREADED,
    VALID_MODES,
    get_conn_mode,
    parse_conn_mode,
    resolve,
)


@pytest.fixture
def clean_env(monkeypatch):
    """清掉变量与冻结状态，保证用例不受宿主环境（含仓库根 .env.local）影响。"""
    monkeypatch.delenv(ENV_KEY, raising=False)
    dcm.reset_state_for_tests()
    yield monkeypatch
    dcm.reset_state_for_tests()


@pytest.fixture(scope="module")
def client():
    from backend.src.apps.system.api.health import router

    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


class TestParseConnMode:
    """纯函数表驱动（安全审计 §8.1 修订：**大小写敏感、不 trim**，且区分未设与设空）。"""

    def test_unset_is_valid_default(self):
        """未设置（``None``）→ 合法默认，不报错。"""
        assert parse_conn_mode(None) == (STATIC, True)

    @pytest.mark.parametrize("raw", ["static", "threaded"])
    def test_only_exact_lowercase_tokens_are_valid(self, raw):
        assert parse_conn_mode(raw) == (raw, True)

    @pytest.mark.parametrize(
        "raw",
        [
            "",  # 显式设空 —— 这是配置事故，不是默认
            "   ",
            "\n",
            "STATIC",  # 大小写变体
            "Static",
            "THREADED",
            "Threaded",
            " threaded ",  # 不 trim
            "static ",
            " static",
            "ture",
            "1",
            "0",
            "true",
            "yes",
            "on",
            "off",
            "threaded mode",
            "a b",
        ],
    )
    def test_everything_else_is_invalid(self, raw):
        """精确 token 之外一律非法：严禁 truthy 强转、严禁别名、不做 case-fold、不 trim。"""
        assert parse_conn_mode(raw) == (STATIC, False)

    def test_set_empty_is_invalid_but_unset_is_valid(self):
        """§8.1 的第三处区分：``os.getenv`` 对「未设」返回 None、对 ``X=`` 返回 ''。"""
        assert parse_conn_mode(None)[1] is True
        assert parse_conn_mode("")[1] is False

    def test_never_raises(self):
        for raw in [None, "", "x", "1", "true", "static", "thr eaded", " static "]:
            parse_conn_mode(raw)  # 不抛即通过


class TestResolveSemantics:
    def test_default_is_static(self, clean_env):
        assert resolve() == STATIC == DEFAULT_MODE

    def test_static_is_implemented(self, clean_env):
        assert dcm.is_implemented(STATIC) is True

    def test_invalid_does_not_abort_but_is_loud(self, clean_env, caplog):
        """MUST-04：非法值 → ERROR + 计数 + 回落 static，**不中止启动**。"""
        clean_env.setenv(ENV_KEY, "bogus")
        before = REGISTRY.get_sample_value("db_conn_mode_invalid_total", {"reason": REASON_UNKNOWN_TOKEN}) or 0

        with caplog.at_level(logging.ERROR, logger="backend.src.shared.core.db_conn_mode"):
            assert resolve() == STATIC  # 不抛异常

        errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
        assert errors, "非法取值必须有 ERROR 日志"
        assert "bogus" in caplog.text, "日志必须含原始值，否则排障还得猜"

        after = REGISTRY.get_sample_value("db_conn_mode_invalid_total", {"reason": REASON_UNKNOWN_TOKEN}) or 0
        assert after == before + 1

    def test_set_empty_string_is_loud_and_degrades(self, clean_env, caplog):
        """对照：未设 = 静默默认；**显式设空 = 响亮报错**（§8.1 第三处区分）。"""
        clean_env.setenv(ENV_KEY, "")
        with caplog.at_level(logging.ERROR, logger="backend.src.shared.core.db_conn_mode"):
            assert resolve() == STATIC  # 仍不中止启动
        assert "取值非法" in caplog.text
        info = dcm.describe()
        assert info["valid"] is False
        assert info["raw"] == "" and info["source"] == "env"
        assert info["degraded"] is True

    def test_unset_is_silent(self, clean_env, caplog):
        """未设不该报错 —— 否则每次启动都刷 ERROR，真错误就被淹了。"""
        with caplog.at_level(logging.ERROR, logger="backend.src.shared.core.db_conn_mode"):
            assert resolve() == STATIC
        assert "取值非法" not in caplog.text
        assert dcm.describe()["source"] == "default"

    def test_metrics_published(self, clean_env):
        clean_env.setenv(ENV_KEY, STATIC)
        resolve()
        assert REGISTRY.get_sample_value("db_conn_mode", {"mode": STATIC, "source": "env"}) == 1
        assert REGISTRY.get_sample_value("db_conn_mode_degraded") == 0

    def test_degraded_metric_set_for_threaded_stub(self, clean_env):
        if THREADED in IMPLEMENTED_MODES:  # pragma: no cover - D03/D04 后
            pytest.skip("threaded 已实现")
        clean_env.setenv(ENV_KEY, THREADED)
        assert resolve() == STATIC
        assert REGISTRY.get_sample_value("db_conn_mode_degraded") == 1


class TestFreezeSemantics:
    """MUST-05：启动期一次，之后冻结。"""

    def test_env_change_after_resolve_has_no_effect(self, clean_env):
        assert resolve() == STATIC
        clean_env.setenv(ENV_KEY, THREADED)
        assert get_conn_mode() == STATIC, "冻结后不得跟随 env 变化（否则模式是薛定谔）"
        if THREADED in IMPLEMENTED_MODES:  # pragma: no cover
            assert resolve() == THREADED
        else:
            assert resolve() == STATIC

    def test_health_reports_frozen_value(self, client, clean_env):
        resolve()
        clean_env.setenv(ENV_KEY, THREADED)
        body = client.get("/health").json()["features"]["db_conn_mode"]
        assert body["requested"] == STATIC
        assert body["resolved"] is True


class TestThreadedUnimplemented:
    def test_degrades_to_static(self, clean_env):
        clean_env.setenv(ENV_KEY, THREADED)
        assert resolve() == (THREADED if THREADED in IMPLEMENTED_MODES else STATIC)

    def test_emits_error_log_once(self, clean_env, caplog):
        if THREADED in IMPLEMENTED_MODES:  # pragma: no cover
            pytest.skip("threaded 已实现，降级告警不再适用")
        clean_env.setenv(ENV_KEY, THREADED)
        with caplog.at_level(logging.ERROR, logger="backend.src.shared.core.db_conn_mode"):
            resolve()
            resolve()
        errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
        assert len(errors) == 1, "降级告警必须刺眼但只喊一次（避免日志刷屏）"

    def test_degraded_log_does_not_claim_missing_busy_timeout(self, clean_env, caplog):
        """QA 复核 F-01 回归：引擎路径**确实**设了 busy_timeout=30000，
        所以日志不得再断言「无 busy_timeout / 5s 即抛」——那会把人引向错误的排障结论。"""
        clean_env.setenv(ENV_KEY, THREADED)
        with caplog.at_level(logging.ERROR, logger="backend.src.shared.core.db_conn_mode"):
            resolve()
        text = caplog.text
        assert "无 busy_timeout" not in text
        assert "5s 后抛" not in text
        assert "busy_timeout=30000" in text


class TestDescribe:
    def test_never_raises_on_invalid(self, clean_env):
        clean_env.setenv(ENV_KEY, "bogus")
        info = dcm.describe()
        assert info["valid"] is False
        assert info["requested"] == STATIC
        assert info["effective"] == STATIC
        assert info["raw"] == "bogus"

    def test_default_snapshot(self, clean_env):
        info = dcm.describe()
        assert (info["requested"], info["effective"], info["degraded"], info["source"]) == (
            STATIC,
            STATIC,
            False,
            "default",
        )

    def test_threaded_snapshot_is_degraded(self, clean_env):
        clean_env.setenv(ENV_KEY, THREADED)
        info = dcm.describe()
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

    def test_engine_uses_frozen_mode(self):
        """engine 读的是冻结值，不是每次重读 env。"""
        engine_module = self._engine_module()
        assert engine_module._conn_mode == get_conn_mode()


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
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["features"]["db_conn_mode"]["valid"] is False
