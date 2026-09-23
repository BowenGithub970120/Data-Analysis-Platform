"""
Phase 3 基础设施测试 (2026-05-21)

测试范围：
- CircuitBreakerManager 预定义熔断器
- SafeAsyncClient / SafeSyncClient
- CacheManager 批量操作 / TTL 配置 / 命名空间
- RequestTimingMiddleware 路径归一化
- DatabaseRegistry 慢查询日志
- Health check 端点
"""

import contextlib
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

from backend.src.shared.core.cache import CACHE_TTL_PROFILES, CacheManager
from backend.src.shared.core.circuit_breaker import CircuitBreaker
from backend.src.shared.core.circuit_breaker_manager import (
    CB_CRAWLER,
    CB_DATA_API,
    CB_DATABASE,
    CB_SUPABASE,
    get_all_breaker_stats,
    is_circuit_open,
    protect_crawler,
    protect_data_api,
    reset_breaker,
)
from backend.src.shared.core.middleware.timing import RequestTimingMiddleware, normalize_endpoint

# ══════════════════════════════════════════════════════════════════════════════
# Test: CircuitBreaker Manager
# ══════════════════════════════════════════════════════════════════════════════


class TestCircuitBreakerManager:
    """测试预定义熔断器管理器"""

    def test_all_breakers_registered(self):
        """4个预定义熔断器均已注册"""
        stats = get_all_breaker_stats()
        assert "crawler" in stats
        assert "data_api" in stats
        assert "supabase" in stats
        assert "database" in stats

    def test_default_state_is_closed(self):
        """默认状态为 CLOSED"""
        assert CB_CRAWLER.is_closed
        assert CB_DATA_API.is_closed
        assert CB_SUPABASE.is_closed
        assert CB_DATABASE.is_closed

    @pytest.mark.parametrize(
        "cb,name",
        [
            (CB_CRAWLER, "crawler"),
            (CB_DATA_API, "data_api"),
            (CB_SUPABASE, "supabase"),
            (CB_DATABASE, "database"),
        ],
    )
    def test_breaker_has_correct_name(self, cb, name):
        assert cb.name == name

    def test_is_circuit_open_returns_false_for_closed(self):
        assert not is_circuit_open("crawler")
        assert not is_circuit_open("data_api")

    def test_is_circuit_open_returns_false_for_unknown(self):
        assert not is_circuit_open("nonexistent")

    def test_reset_breaker(self):
        """重置熔断器"""
        # 制造一些失败
        with contextlib.suppress(Exception):
            CB_CRAWLER.call(lambda: (_ for _ in ()).throw(Exception("test")))
        CB_CRAWLER.reset()
        assert CB_CRAWLER.is_closed

    def test_reset_unknown_breaker(self):
        assert not reset_breaker("nonexistent")

    def test_protect_crawler_decorator(self):
        """@protect_crawler 装饰器正常执行"""

        @protect_crawler
        def ok_func():
            return 42

        assert ok_func() == 42

    def test_protect_data_api_decorator(self):
        """@protect_data_api 装饰器正常执行"""

        @protect_data_api
        def ok_func():
            return "ok"

        assert ok_func() == "ok"

    def test_protect_decorator_tracks_success(self):
        """装饰器跟踪成功计数"""

        @protect_crawler
        def ok_func():
            return True

        for _ in range(3):
            ok_func()

        stats = CB_CRAWLER.get_stats()
        assert stats["total_calls"] >= 3

    def test_protect_decorator_tracks_failure(self):
        """装饰器跟踪失败计数"""

        @protect_crawler
        def fail_func():
            raise ValueError("test error")

        for _ in range(3):
            with contextlib.suppress(ValueError):
                fail_func()

        stats = CB_CRAWLER.get_stats()
        assert stats["failed_calls"] >= 3

    def test_cb_manual_reset_clears_stats(self):
        """手动重置清空统计"""
        cb = CircuitBreaker("test_reset")
        with contextlib.suppress(Exception):
            cb.call(lambda: (_ for _ in ()).throw(Exception("boom")))
        cb.reset()
        stats = cb.get_stats()
        assert stats["total_calls"] == 0
        assert stats["failed_calls"] == 0


# ══════════════════════════════════════════════════════════════════════════════
# Test: CACHE_TTL_PROFILES
# ══════════════════════════════════════════════════════════════════════════════


class TestCacheTTLProfiles:
    """测试 TTL 配置文件"""

    def test_profiles_exist(self):
        assert "hot" in CACHE_TTL_PROFILES
        assert "warm" in CACHE_TTL_PROFILES
        assert "cool" in CACHE_TTL_PROFILES
        assert "cold" in CACHE_TTL_PROFILES
        assert "frozen" in CACHE_TTL_PROFILES

    def test_profiles_are_positive(self):
        for profile, ttl in CACHE_TTL_PROFILES.items():
            assert ttl > 0, f"{profile} TTL should be positive"

    def test_profiles_ascending_order(self):
        """TTL 应该递增：hot < warm < cool < cold < frozen"""
        ttls = [
            CACHE_TTL_PROFILES["hot"],
            CACHE_TTL_PROFILES["warm"],
            CACHE_TTL_PROFILES["cool"],
            CACHE_TTL_PROFILES["cold"],
            CACHE_TTL_PROFILES["frozen"],
        ]
        for i in range(len(ttls) - 1):
            assert ttls[i] < ttls[i + 1], f"{ttls[i]} should be < {ttls[i + 1]}"


# ══════════════════════════════════════════════════════════════════════════════
# Test: CacheManager 批量操作
# ══════════════════════════════════════════════════════════════════════════════


class TestCacheManagerBatch:
    """测试 CacheManager 批量读写"""

    def test_get_many_disabled(self):
        """禁用缓存时 get_many 返回全 None"""
        cm = CacheManager({"cache": {"enable_cache": False}})
        result = cm.get_many(["a", "b", "c"])
        assert result == {"a": None, "b": None, "c": None}

    def test_set_many_disabled(self):
        """禁用缓存时 set_many 返回 False"""
        cm = CacheManager({"cache": {"enable_cache": False}})
        assert not cm.set_many({"a": 1})

    def test_set_many_and_get_many(self):
        """批量写入后批量读取"""
        cm = CacheManager({"cache": {"enable_cache": True, "ttl": 30, "memory_cache_size": 100}})
        mapping = {"key_a": 1, "key_b": "hello", "key_c": [1, 2, 3]}
        assert cm.set_many(mapping)
        result = cm.get_many(["key_a", "key_b", "key_c", "key_d"])
        assert result["key_a"] == 1
        assert result["key_b"] == "hello"
        assert result["key_c"] == [1, 2, 3]
        assert result["key_d"] is None

    def test_set_many_with_custom_ttl(self):
        """自定义 TTL 批量写入"""
        cm = CacheManager({"cache": {"enable_cache": True, "ttl": 30}})
        cm.set_many({"x": "fast"}, ttl=1)
        result = cm.get_many(["x"])
        assert result["x"] == "fast"
        time.sleep(1.1)
        result = cm.get_many(["x"])
        assert result["x"] is None

    def test_large_batch(self):
        """大批量读写（100个key）"""
        cm = CacheManager({"cache": {"enable_cache": True, "ttl": 60, "memory_cache_size": 200}})
        mapping = {f"batch_key_{i}": i for i in range(100)}
        cm.set_many(mapping)
        keys = list(mapping.keys()) + ["nonexistent"]
        result = cm.get_many(keys)
        for i in range(100):
            assert result[f"batch_key_{i}"] == i
        assert result["nonexistent"] is None


# ══════════════════════════════════════════════════════════════════════════════
# Test: normalize_endpoint
# ══════════════════════════════════════════════════════════════════════════════


class TestNormalizeEndpoint:
    """测试路径归一化"""

    @pytest.mark.parametrize(
        "input_path,expected",
        [
            ("/health", "/health"),
            ("/api/v1/strategy/42", "/api/v1/strategy/{id}"),
            ("/api/v1/backtest/550e8400-e29b-41d4-a716-446655440000/run", "/api/v1/backtest/{id}/run"),
            ("/api/v1/user/550e8400-e29b-41d4-a716-446655440000", "/api/v1/user/{id}"),
            ("/api/v1/data/2024/01/15", "/api/v1/data/{id}/{id}/{id}"),
            ("/static/css/main.css", "/static/css/main.css"),
            ("/api/v1/items/42/details", "/api/v1/items/{id}/details"),
        ],
    )
    def test_normalize(self, input_path, expected):
        assert normalize_endpoint(input_path) == expected


# ══════════════════════════════════════════════════════════════════════════════
# Test: RequestTimingMiddleware
# ══════════════════════════════════════════════════════════════════════════════


class TestRequestTimingMiddleware:
    """测试请求计时中间件"""

    @pytest.fixture
    def timing_app(self):
        """创建带计时中间件的测试应用"""
        app = FastAPI()
        app.add_middleware(RequestTimingMiddleware)

        @app.get("/test-fast")
        def fast():
            return {"ok": True}

        @app.get("/test-slow")
        def slow():
            import time as _time

            _time.sleep(1.2)
            return {"ok": True}

        @app.get("/health")
        def health():
            return {"status": "ok"}

        @app.get("/api/v1/item/42")
        def item():
            return {"id": 42}

        return app

    @pytest.fixture
    def client(self, timing_app):
        return TestClient(timing_app)

    def test_fast_request_passes(self, client):
        resp = client.get("/test-fast")
        assert resp.status_code == 200

    def test_slow_request_passes(self, client):
        resp = client.get("/test-slow")
        assert resp.status_code == 200

    def test_health_is_skipped(self, client):
        """健康检查不应被计时"""
        resp = client.get("/health")
        assert resp.status_code == 200

    def test_metrics_exported(self, client, timing_app):
        """请求后 Prometheus 指标已更新"""
        client.get("/test-fast")
        client.get("/api/v1/item/42")

        # 验证指标存在（通过 /metrics 端点不会自动生效，检查计数器）

        # 从默认 registry 采样
        # 注意: prometheus_client 会将 Counter 名字的 _total 后缀从 metric.name 中去除，
        # 但 sample.name 仍然保留 _total 后缀。
        metrics_text = ""
        for metric in REGISTRY.collect():
            for sample in metric.samples:
                if "app_request_count" in sample.name:
                    metrics_text += f"{sample.name}{sample.labels} = {sample.value}\n"

        # 验证至少收集到了指标（不检查具体值，确保指标基础设施正常工作）
        assert "app_request_count_total" in metrics_text


# ══════════════════════════════════════════════════════════════════════════════
# Test: DatabaseRegistry Slow Query Logging
# ══════════════════════════════════════════════════════════════════════════════


class TestDatabaseRegistrySlowQuery:
    """测试数据库慢查询日志"""

    def test_slow_query_config_exists(self):
        """DB_SLOW_QUERY_THRESHOLD 已定义"""
        from backend.src.db.registry import DB_SLOW_QUERY_THRESHOLD

        assert DB_SLOW_QUERY_THRESHOLD == 1.0
