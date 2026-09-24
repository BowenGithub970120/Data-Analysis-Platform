"""cattle_global DDD 模式开关契约（P2-4 复核，2026-09-24）。

锁死三件事
----------
1. **判定规则本身**：环境变量优先级、大小写、空白、缺省值。
2. **``/health`` 与 ``/features`` 必须给出同一个答案** —— 这正是原始缺陷所在：
   两处各写了一份 ``os.getenv("VITE_...") == "true"``，只要有人改其中一处，
   前端就会在「初始化走 /health」与「直接查 /features」两条路径上拿到矛盾的开关。
3. **前端读取的字段路径存在**：``initCGDDDMode()`` 读的是
   ``GET /health`` → ``body.features.cattle_global_ddd_mode``（见
   ``src/api/system/cattle-global-ddd.ts``）。字段改名/挪位置都会静默回退到
   编译时常量，表现为「开关设了但没生效」。
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.src.apps.system.api.health import (
    _DDD_MODE_ENV_KEYS,
    ddd_mode_enabled,
    router,
)


@pytest.fixture
def clean_env(monkeypatch):
    """清掉所有相关变量，保证用例不受宿主环境（含仓库根 .env.local）影响。"""
    for key in _DDD_MODE_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    return monkeypatch


@pytest.fixture(scope="module")
def client():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


class TestDddModeEnabled:
    def test_defaults_to_false_when_unset(self, clean_env):
        assert ddd_mode_enabled() is False

    @pytest.mark.parametrize("raw", ["true", "TRUE", "True", "tRuE", " true ", "true\n"])
    def test_truthy_variants(self, clean_env, raw):
        clean_env.setenv("CATTLE_GLOBAL_USE_DDD_MODE", raw)
        assert ddd_mode_enabled() is True

    @pytest.mark.parametrize("raw", ["false", "FALSE", "0", "no", "true1", "1"])
    def test_falsy_variants(self, clean_env, raw):
        clean_env.setenv("CATTLE_GLOBAL_USE_DDD_MODE", raw)
        assert ddd_mode_enabled() is False

    def test_unprefixed_name_wins(self, clean_env):
        """不带 VITE_ 前缀的是后端语义名，优先级更高。"""
        clean_env.setenv("VITE_CATTLE_GLOBAL_USE_DDD_MODE", "false")
        clean_env.setenv("CATTLE_GLOBAL_USE_DDD_MODE", "true")
        assert ddd_mode_enabled() is True

    def test_falls_back_to_vite_name(self, clean_env):
        """历史兼容：只设 VITE_ 版时仍生效（仓库根 .env.local 的现状）。"""
        clean_env.setenv("VITE_CATTLE_GLOBAL_USE_DDD_MODE", "true")
        assert ddd_mode_enabled() is True

    def test_blank_value_does_not_shadow_fallback(self, clean_env):
        """空串/纯空白不应把回退项挡掉。"""
        clean_env.setenv("CATTLE_GLOBAL_USE_DDD_MODE", "   ")
        clean_env.setenv("VITE_CATTLE_GLOBAL_USE_DDD_MODE", "true")
        assert ddd_mode_enabled() is True


class TestEndpointConsistency:
    def test_health_exposes_path_read_by_frontend(self, client):
        body = client.get("/health").json()
        assert isinstance(body["features"]["cattle_global_ddd_mode"], bool)

    def test_features_endpoint_matches_health(self, client):
        health_val = client.get("/health").json()["features"]["cattle_global_ddd_mode"]
        features_val = client.get("/features").json()["cattle_global_ddd_mode"]
        assert health_val == features_val

    def test_both_endpoints_track_env_live(self, clean_env, client):
        """两个端点都要反映「当前」环境变量，不能各自缓存成不同答案。"""
        for raw, expected in (("true", True), ("false", False)):
            clean_env.setenv("CATTLE_GLOBAL_USE_DDD_MODE", raw)
            assert client.get("/health").json()["features"]["cattle_global_ddd_mode"] is expected
            assert client.get("/features").json()["cattle_global_ddd_mode"] is expected

    def test_vite_only_env_is_visible_through_endpoints(self, clean_env, client):
        """只配 VITE_ 版（历史写法）时，端点也必须反映为开启。"""
        clean_env.setenv("VITE_CATTLE_GLOBAL_USE_DDD_MODE", "true")
        assert client.get("/health").json()["features"]["cattle_global_ddd_mode"] is True
        assert client.get("/features").json()["cattle_global_ddd_mode"] is True


class TestEnvKeyDeclaration:
    def test_unprefixed_key_is_primary(self):
        """顺序即优先级：不带前缀的必须排第一。"""
        assert _DDD_MODE_ENV_KEYS[0] == "CATTLE_GLOBAL_USE_DDD_MODE"

    def test_vite_key_kept_for_backward_compat(self):
        assert "VITE_CATTLE_GLOBAL_USE_DDD_MODE" in _DDD_MODE_ENV_KEYS
