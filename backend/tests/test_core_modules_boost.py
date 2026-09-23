"""
Comprehensive tests for backend/core/ and backend/modules/ modules.

# ============================================================================
# TODO(P2): 此文件超过 1000 行，建议拆分为多个独立测试文件
#   拆分建议：按 TestClass 或功能模块拆分为独立文件
#   例如：test_xxx_part1.py, test_xxx_part2.py 或 test_xxx_feature_a.py
#   拆分后删除此注释。
# ============================================================================

Covers: cache, circuit_breaker, safe_http, exceptions, responses, helpers,
event_bus, metrics, router_registry, logs, and more.
"""

import json
import os
import sys
import time
from unittest.mock import MagicMock, patch

import pytest

# Ensure backend is on path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))


# ══════════════════════════════════════════════════════════════════════════════
# helpers.py
# ══════════════════════════════════════════════════════════════════════════════


class TestHelpers:
    """Tests for backend.src.shared.core.helpers"""

    def test_build_multi_value_condition_empty(self):
        from backend.src.shared.core.helpers import build_multi_value_condition

        cond, params = build_multi_value_condition("col", "")
        assert cond is None
        assert params == []

    def test_build_multi_value_condition_none(self):
        from backend.src.shared.core.helpers import build_multi_value_condition

        cond, params = build_multi_value_condition("col", None)
        assert cond is None
        assert params == []

    def test_build_multi_value_condition_single(self):
        from backend.src.shared.core.helpers import build_multi_value_condition

        cond, params = build_multi_value_condition("col", "val1")
        assert cond == "((col = ?))"
        assert params == ["val1"]

    def test_build_multi_value_condition_multiple(self):
        from backend.src.shared.core.helpers import build_multi_value_condition

        cond, params = build_multi_value_condition("col", "val1,val2,val3")
        assert "col = ?" in cond
        assert params == ["val1", "val2", "val3"]

    def test_build_multi_value_condition_with_empty(self):
        from backend.src.shared.core.helpers import build_multi_value_condition

        cond, params = build_multi_value_condition("col", "val1,__EMPTY__")
        assert "IS NULL" in cond
        assert params == ["val1"]

    def test_build_multi_value_condition_only_empty(self):
        from backend.src.shared.core.helpers import build_multi_value_condition

        cond, params = build_multi_value_condition("col", "__EMPTY__")
        assert "IS NULL" in cond
        assert params == []

    def test_build_multi_value_condition_spaces(self):
        from backend.src.shared.core.helpers import build_multi_value_condition

        cond, params = build_multi_value_condition("col", " v1 , v2 , v3 ")
        assert params == ["v1", "v2", "v3"]

    def test_utc_now_iso(self):
        from backend.src.shared.core.helpers import utc_now_iso

        result = utc_now_iso()
        assert "T" in result
        assert result.endswith("Z")
        assert len(result) == 20  # YYYY-MM-DDTHH:MM:SSZ

    def test_json_dumps_none(self):
        from backend.src.shared.core.helpers import json_dumps

        assert json_dumps(None) == "{}"

    def test_json_dumps_dict(self):
        from backend.src.shared.core.helpers import json_dumps

        result = json_dumps({"a": 1})
        parsed = json.loads(result)
        assert parsed == {"a": 1}

    def test_json_dumps_list(self):
        from backend.src.shared.core.helpers import json_dumps

        result = json_dumps([1, 2, 3])
        parsed = json.loads(result)
        assert parsed == [1, 2, 3]

    def test_json_loads_none(self):
        from backend.src.shared.core.helpers import json_loads

        assert json_loads(None) == {}
        assert json_loads(None, default=[]) == []
        assert json_loads("") == {}

    def test_json_loads_valid(self):
        from backend.src.shared.core.helpers import json_loads

        assert json_loads('{"a": 1}') == {"a": 1}
        assert json_loads("[1, 2]") == [1, 2]

    def test_json_loads_invalid(self):
        from backend.src.shared.core.helpers import json_loads

        result = json_loads("not json")
        assert result == {}
        result = json_loads("not json", default=[])
        assert result == []

    def test_row_to_dict(self):
        import sqlite3

        from backend.src.shared.core.helpers import row_to_dict

        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.execute("CREATE TABLE t (a, b)")
        conn.execute("INSERT INTO t VALUES (1, 'hello')")
        row = conn.execute("SELECT * FROM t").fetchone()
        d = row_to_dict(row)
        assert d == {"a": 1, "b": "hello"}
        conn.close()


# ══════════════════════════════════════════════════════════════════════════════
# cache.py - MemoryCache
# ══════════════════════════════════════════════════════════════════════════════


class TestMemoryCache:
    """Tests for MemoryCache (L1 in-memory cache)"""

    def test_init_defaults(self):
        from backend.src.shared.core.cache import MemoryCache

        mc = MemoryCache()
        assert mc.max_size == 1000
        assert mc.default_ttl == 300
        assert len(mc.cache) == 0

    def test_init_custom(self):
        from backend.src.shared.core.cache import MemoryCache

        mc = MemoryCache(max_size=10, ttl=60)
        assert mc.max_size == 10
        assert mc.default_ttl == 60

    def test_set_and_get(self):
        from backend.src.shared.core.cache import MemoryCache

        mc = MemoryCache()
        mc.set("key1", "value1")
        assert mc.get("key1") == "value1"

    def test_get_missing(self):
        from backend.src.shared.core.cache import MemoryCache

        mc = MemoryCache()
        assert mc.get("nonexistent") is None

    def test_set_with_custom_ttl(self):
        from backend.src.shared.core.cache import MemoryCache

        mc = MemoryCache()
        mc.set("key1", "value1", ttl=999)
        assert mc.get("key1") == "value1"

    def test_delete(self):
        from backend.src.shared.core.cache import MemoryCache

        mc = MemoryCache()
        mc.set("key1", "value1")
        mc.delete("key1")
        assert mc.get("key1") is None

    def test_delete_nonexistent(self):
        from backend.src.shared.core.cache import MemoryCache

        mc = MemoryCache()
        mc.delete("nonexistent")  # should not raise

    def test_clear(self):
        from backend.src.shared.core.cache import MemoryCache

        mc = MemoryCache()
        mc.set("a", 1)
        mc.set("b", 2)
        mc.clear()
        assert mc.get("a") is None
        assert mc.get("b") is None
        assert len(mc.cache) == 0

    def test_expiration(self):
        from backend.src.shared.core.cache import MemoryCache

        mc = MemoryCache(ttl=0)
        mc.set("key", "value", ttl=-1)  # immediately expired with negative TTL
        # TTL is added to time.time(), so negative TTL would have expired already
        assert mc.get("key") is None

    def test_lru_eviction(self):
        from backend.src.shared.core.cache import MemoryCache

        mc = MemoryCache(max_size=3)
        mc.set("a", 1)
        time.sleep(0.01)
        mc.set("b", 2)
        time.sleep(0.01)
        mc.set("c", 3)
        time.sleep(0.01)
        # access 'a' to make it most recent
        mc.get("a")
        time.sleep(0.01)
        # add 'd' which should evict 'b' (least recently used)
        mc.set("d", 4)
        # 'b' should be evicted (oldest) or some other key; check 3 of 4 exist
        existing = [k for k in ("a", "b", "c", "d") if mc.get(k) is not None]
        assert len(existing) == 3
        assert mc.get("d") == 4  # newly added

    def test_update_existing_key(self):
        from backend.src.shared.core.cache import MemoryCache

        mc = MemoryCache(max_size=3)
        mc.set("a", 1)
        mc.set("b", 2)
        mc.set("c", 3)
        mc.set("a", 99)
        assert mc.get("a") == 99

    def test_get_stats(self):
        from backend.src.shared.core.cache import MemoryCache

        mc = MemoryCache(max_size=10)
        mc.set("a", 1)
        mc.set("b", 2)
        stats = mc.get_stats()
        assert stats["size"] == 2
        assert stats["max_size"] == 10

    def test_complex_value_types(self):
        from backend.src.shared.core.cache import MemoryCache

        mc = MemoryCache()
        mc.set("list", [1, 2, 3])
        mc.set("dict", {"x": "y"})
        mc.set("number", 42)
        mc.set("none_val", None)
        assert mc.get("list") == [1, 2, 3]
        assert mc.get("dict") == {"x": "y"}
        assert mc.get("number") == 42
        assert mc.get("none_val") is None

    def test_lru_order_with_repeated_access(self):
        from backend.src.shared.core.cache import MemoryCache

        mc = MemoryCache(max_size=2)
        mc.set("a", 1)
        mc.set("b", 2)
        # 访问 a 把它移到最近
        mc.get("a")
        mc.set("c", 3)  # 此时应淘汰 b
        assert mc.get("a") == 1
        assert mc.get("b") is None
        assert mc.get("c") == 3


# ══════════════════════════════════════════════════════════════════════════════
# cache.py - RedisCache
# ══════════════════════════════════════════════════════════════════════════════


class TestRedisCache:
    """Tests for RedisCache (L2 Redis cache with graceful degradation)"""

    def test_init_defaults(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        assert rc.url == "redis://localhost:6379"
        assert rc.default_ttl == 3600
        assert rc.key_prefix == "art:"
        assert rc._available is None

    def test_init_custom(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379", ttl=600, key_prefix="test:")
        assert rc.default_ttl == 600
        assert rc.key_prefix == "test:"

    def test_full_key(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379", key_prefix="pfx:")
        assert rc._full_key("mykey") == "pfx:mykey"

    def test_is_available_when_unavailable(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        rc._available = False
        assert not rc.is_available

    def test_get_when_not_available(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        rc._available = False
        assert rc.get("key") is None

    def test_set_when_not_available(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        rc._available = False
        assert rc.set("key", "value") is False

    def test_delete_when_not_available(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        rc._available = False
        assert rc.delete("key") is False

    def test_clear_when_not_available(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        rc._available = False
        assert rc.clear() is False

    def test_get_many_when_not_available(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        rc._available = False
        result = rc.get_many(["k1", "k2"])
        assert result == {"k1": None, "k2": None}

    def test_set_many_when_not_available(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        rc._available = False
        assert rc.set_many({"k1": "v1"}) is False

    def test_clear_namespace_when_not_available(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        rc._available = False
        assert rc.clear_namespace("ns") == 0

    def test_get_namespace_keys_when_not_available(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        rc._available = False
        assert rc.get_namespace_keys("ns") == []

    def test_get_stats_when_not_available(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        rc._available = False
        stats = rc.get_stats()
        assert stats == {"available": False, "size": 0}

    def test_connect_failure_marks_unavailable(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:19999")
        rc._ensure_client()
        assert rc._available is False
        assert rc._client is None

    def test_second_connection_attempt_skips(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:19999")
        rc._available = False
        rc._ensure_client()
        assert rc._available is False

    def test_get_with_mock_redis(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        mock_redis = MagicMock()
        mock_redis.get.return_value = '{"hello": "world"}'
        rc._client = mock_redis
        rc._available = True
        result = rc.get("testkey")
        assert result == {"hello": "world"}

    def test_set_with_mock_redis(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        mock_redis = MagicMock()
        rc._client = mock_redis
        rc._available = True
        result = rc.set("testkey", {"a": 1})
        assert result is True
        mock_redis.setex.assert_called_once()

    def test_delete_with_mock_redis(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        mock_redis = MagicMock()
        rc._client = mock_redis
        rc._available = True
        result = rc.delete("testkey")
        assert result is True

    def test_get_json_decode_error(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        mock_redis = MagicMock()
        mock_redis.get.return_value = "not json"
        rc._client = mock_redis
        rc._available = True
        result = rc.get("testkey")
        assert result is None

    def test_set_serialization_error(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        mock_redis = MagicMock()
        mock_redis.setex.side_effect = Exception("boom")
        rc._client = mock_redis
        rc._available = True
        result = rc.set("testkey", {"a": 1})
        assert result is False

    def test_get_many_with_mock(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        mock_redis = MagicMock()
        mock_pipe = MagicMock()
        mock_pipe.execute.return_value = ['{"a": 1}', None]
        mock_redis.pipeline.return_value = mock_pipe
        rc._client = mock_redis
        rc._available = True
        result = rc.get_many(["k1", "k2"])
        assert result["k1"] == {"a": 1}
        assert result["k2"] is None

    def test_set_many_with_mock(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        mock_redis = MagicMock()
        mock_pipe = MagicMock()
        mock_redis.pipeline.return_value = mock_pipe
        rc._client = mock_redis
        rc._available = True
        result = rc.set_many({"k1": "v1", "k2": "v2"})
        assert result is True

    def test_clear_with_mock(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        mock_redis = MagicMock()
        mock_redis.scan.return_value = (0, [])
        rc._client = mock_redis
        rc._available = True
        result = rc.clear()
        assert result is True

    def test_clear_namespace_with_mock(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        mock_redis = MagicMock()
        mock_redis.scan.side_effect = [(0, [])]
        rc._client = mock_redis
        rc._available = True
        result = rc.clear_namespace("test")
        assert result == 0

    def test_get_namespace_keys_with_mock(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        mock_redis = MagicMock()
        mock_redis.scan.return_value = (0, [b"art:test:key1", b"art:test:key2"])
        rc._client = mock_redis
        rc._available = True
        result = rc.get_namespace_keys("test")
        assert b"art:test:key1" in result or "art:test:key1" in result

    def test_get_stats_with_mock(self):
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://localhost:6379")
        mock_redis = MagicMock()
        mock_redis.info.return_value = {"used_memory_human": "1M"}
        mock_redis.scan.return_value = (0, ["k1", "k2"])
        rc._client = mock_redis
        rc._available = True
        stats = rc.get_stats()
        assert stats["available"] is True
        assert stats["size"] == 2
        assert stats["used_memory_human"] == "1M"


# ══════════════════════════════════════════════════════════════════════════════
# cache.py - CacheManager
# ══════════════════════════════════════════════════════════════════════════════


class TestCacheManager:
    """Tests for CacheManager (L1 + L2 two-level cache)"""

    def test_init_default(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        assert cm.enabled is True
        assert cm.ttl == 300
        assert cm._l2 is None

    def test_init_disabled(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager({"cache": {"enable_cache": False}})
        assert cm.enabled is False

    def test_get_when_disabled(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager({"cache": {"enable_cache": False}})
        assert cm.get("key") is None

    def test_set_when_disabled(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager({"cache": {"enable_cache": False}})
        assert cm.set("key", "value") is False

    def test_set_and_get(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        cm.set("key1", "value1")
        assert cm.get("key1") == "value1"

    def test_get_missing(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        assert cm.get("nonexistent") is None

    def test_delete(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        cm.set("key1", "value1")
        cm.delete("key1")
        assert cm.get("key1") is None

    def test_clear_all(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        cm.set("a", 1)
        cm.set("b", 2)
        cm.clear_all()
        assert cm.get("a") is None
        assert cm.get("b") is None

    def test_get_hit_counts(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        cm.set("k", "v")
        cm.get("k")  # hit
        cm.get("missing")  # miss
        assert cm.l1_hit >= 1
        assert cm.l1_miss >= 1

    def test_set_many(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        result = cm.set_many({"a": 1, "b": 2})
        assert result is True
        assert cm.get("a") == 1
        assert cm.get("b") == 2

    def test_get_many(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        cm.set("a", 1)
        cm.set("c", 3)
        result = cm.get_many(["a", "b", "c"])
        assert result["a"] == 1
        assert result["b"] is None
        assert result["c"] == 3

    def test_get_many_disabled(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager({"cache": {"enable_cache": False}})
        result = cm.get_many(["a", "b"])
        assert result == {"a": None, "b": None}

    def test_set_many_disabled(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager({"cache": {"enable_cache": False}})
        assert cm.set_many({"a": 1}) is False

    def test_get_stats(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        cm.set("a", 1)
        cm.get("a")
        cm.get("missing")
        stats = cm.get_stats()
        assert stats["enabled"] is True
        assert "l1" in stats
        assert "l2" in stats

    def test_get_stats_zero_hits(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        stats = cm.get_stats()
        assert stats["enabled"] is True
        assert stats["l1"]["hit_rate"] == 0.0

    def test_generate_cache_key(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        key = cm._generate_cache_key("func", a=1, b="test")
        assert isinstance(key, str)
        assert key.startswith(cm._key_prefix)

    def test_cached_decorator(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        call_count = [0]

        @cm.cached("test_func")
        def my_func(x):
            call_count[0] += 1
            return x * 2

        result1 = my_func(x=5)
        result2 = my_func(x=5)  # should hit cache
        result3 = my_func(x=10)  # different args

        assert result1 == 10
        assert result2 == 10
        assert result3 == 20
        assert call_count[0] == 2  # first call + different args

    def test_cached_decorator_disabled(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager({"cache": {"enable_cache": False}})
        call_count = [0]

        @cm.cached("test_func")
        def my_func(x):
            call_count[0] += 1
            return x * 2

        result1 = my_func(x=5)
        result2 = my_func(x=5)

        assert result1 == 10
        assert result2 == 10
        assert call_count[0] == 2  # both calls executed

    def test_clear_namespace_no_l2(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        assert cm.clear_namespace("test") == 0

    def test_get_namespace_keys_no_l2(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        assert cm.get_namespace_keys("test") == []

    def test_without_redis_url(self):
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager({"cache": {"redis_url": ""}})
        assert cm._l2 is None


# ══════════════════════════════════════════════════════════════════════════════
# cache.py - CACHE_TTL_PROFILES
# ══════════════════════════════════════════════════════════════════════════════


class TestCacheTTLProfiles:
    """Tests for cache TTL profiles configuration"""

    def test_ttl_profiles_exist(self):
        from backend.src.shared.core.cache import CACHE_TTL_PROFILES

        assert "hot" in CACHE_TTL_PROFILES
        assert "warm" in CACHE_TTL_PROFILES
        assert "cool" in CACHE_TTL_PROFILES
        assert "cold" in CACHE_TTL_PROFILES
        assert "frozen" in CACHE_TTL_PROFILES
        assert CACHE_TTL_PROFILES["hot"] == 30
        assert CACHE_TTL_PROFILES["warm"] == 300
        assert CACHE_TTL_PROFILES["cool"] == 1800
        assert CACHE_TTL_PROFILES["cold"] == 7200
        assert CACHE_TTL_PROFILES["frozen"] == 86400


# ══════════════════════════════════════════════════════════════════════════════
# circuit_breaker.py
# ══════════════════════════════════════════════════════════════════════════════


class TestCircuitBreaker:
    """Tests for CircuitBreaker state machine"""

    def test_init_defaults(self):
        from backend.src.shared.core.circuit_breaker import CircuitBreaker, CircuitState

        cb = CircuitBreaker("test")
        assert cb.name == "test"
        assert cb.state == CircuitState.CLOSED
        assert cb.is_closed is True
        assert cb.is_open is False
        assert cb.is_half_open is False

    def test_init_custom(self):
        from backend.src.shared.core.circuit_breaker import CircuitBreaker

        cb = CircuitBreaker(
            "test", failure_threshold=0.3, success_threshold=5, recovery_timeout=60, half_open_max_calls=10
        )
        assert cb.config.failure_threshold == 0.3
        assert cb.config.success_threshold == 5
        assert cb.config.recovery_timeout == 60
        assert cb.config.half_open_max_calls == 10

    def test_call_success(self):
        from backend.src.shared.core.circuit_breaker import CircuitBreaker

        cb = CircuitBreaker("test")

        def ok():
            return "success"

        result = cb.call(ok)
        assert result == "success"
        assert cb.state.value == 0  # CLOSED

    def test_call_failure_stays_closed_below_threshold(self):
        from backend.src.shared.core.circuit_breaker import CircuitBreaker

        cb = CircuitBreaker("test", failure_threshold=0.5)

        def fail():
            raise ValueError("boom")

        with pytest.raises(ValueError):
            cb.call(fail)
        assert cb._failed_calls == 1
        assert cb._total_calls == 1

    def test_call_failure_opens_above_threshold(self):
        from backend.src.shared.core.circuit_breaker import CircuitBreaker

        # threshold 0.5 means >50% failure rate triggers OPEN
        # Need 2 calls: 2 failures / 2 = 100% > 50%
        cb = CircuitBreaker("test", failure_threshold=0.5)

        def fail():
            raise ValueError("boom")

        # First failure: rate = 1/1 = 100% > 50%, opens immediately
        with pytest.raises(ValueError):
            cb.call(fail)
        assert cb.is_open is True

    def test_call_rejected_when_open(self):
        from backend.src.shared.core.circuit_breaker import CircuitBreaker, CircuitOpenError

        cb = CircuitBreaker("test")
        cb._state = cb._state.__class__.OPEN
        cb._opened_at = time.time()

        def ok():
            return "ok"

        with pytest.raises(CircuitOpenError):
            cb.call(ok)

    def test_call_fallback_when_open(self):
        from backend.src.shared.core.circuit_breaker import CircuitBreaker

        cb = CircuitBreaker("test")
        cb._state = cb._state.__class__.OPEN
        cb._opened_at = time.time()

        def ok():
            return "ok"

        def fallback():
            return "fallback_val"

        result = cb.call(ok, fallback=fallback)
        assert result == "fallback_val"

    def test_open_after_recovery_timeout_goes_half_open(self):
        from backend.src.shared.core.circuit_breaker import CircuitBreaker

        cb = CircuitBreaker("test", recovery_timeout=-1)  # immediately timeout
        cb._state = cb._state.__class__.OPEN
        cb._opened_at = time.time() - 10  # past
        state = cb._get_state()
        assert state.value == 2  # HALF_OPEN

    def test_half_open_success_closes(self):
        from backend.src.shared.core.circuit_breaker import CircuitBreaker

        cb = CircuitBreaker("test", success_threshold=1)
        cb._state = cb._state.__class__.HALF_OPEN
        cb._half_open_successes = 0

        def ok():
            return "ok"

        result = cb.call(ok)
        assert result == "ok"
        # After success_threshold=1 success, should close
        assert cb.is_closed is True

    def test_half_open_failure_opens(self):
        from backend.src.shared.core.circuit_breaker import CircuitBreaker

        cb = CircuitBreaker("test")
        cb._state = cb._state.__class__.HALF_OPEN

        def fail():
            raise ValueError("boom")

        with pytest.raises(ValueError):
            cb.call(fail)
        assert cb.is_open is True

    def test_excluded_exceptions_not_counted(self):
        from backend.src.shared.core.circuit_breaker import CircuitBreaker

        cb = CircuitBreaker("test", failure_threshold=0.5, excluded_exceptions=(ValueError,))

        def fail():
            raise ValueError("excluded")

        with pytest.raises(ValueError):
            cb.call(fail)
        assert cb._failed_calls == 0  # not counted

    def test_reset(self):
        from backend.src.shared.core.circuit_breaker import CircuitBreaker

        cb = CircuitBreaker("test")
        cb._state = cb._state.__class__.OPEN
        cb._failed_calls = 10
        cb._total_calls = 20
        cb.reset()
        assert cb.is_closed is True
        assert cb._failed_calls == 0
        assert cb._total_calls == 0
        assert cb._opened_at is None

    def test_get_stats(self):
        from backend.src.shared.core.circuit_breaker import CircuitBreaker

        cb = CircuitBreaker("test")
        cb._total_calls = 10
        cb._failed_calls = 3
        stats = cb.get_stats()
        assert stats["name"] == "test"
        assert stats["failed_calls"] == 3
        assert stats["total_calls"] == 10
        assert stats["failure_rate"] == 0.3

    def test_get_stats_zero_calls(self):
        from backend.src.shared.core.circuit_breaker import CircuitBreaker

        cb = CircuitBreaker("test")
        stats = cb.get_stats()
        assert stats["failure_rate"] == 0.0

    def test_call_sync_raises_error_for_async_func(self):
        from backend.src.shared.core.circuit_breaker import CircuitBreaker

        cb = CircuitBreaker("test")

        async def async_fail():
            return "test"

        with pytest.raises(TypeError, match="acall"):
            cb.call(async_fail)


# Test CircuitOpenError directly
class TestCircuitOpenError:
    def test_create(self):
        from backend.src.shared.core.circuit_breaker import CircuitOpenError

        err = CircuitOpenError("Circuit is open", circuit_name="test")
        assert str(err) == "Circuit is open"
        assert err.circuit_name == "test"


# ══════════════════════════════════════════════════════════════════════════════
# circuit_breaker.py - Registry functions
# ══════════════════════════════════════════════════════════════════════════════


class TestCircuitBreakerRegistry:
    """Tests for global circuit breaker registry"""

    def test_register_and_get(self):
        from backend.src.shared.core.circuit_breaker import (
            CircuitBreaker,
            get_circuit_breaker,
            register_circuit_breaker,
        )

        cb = CircuitBreaker("mycb")
        register_circuit_breaker(cb)
        assert get_circuit_breaker("mycb") is cb

    def test_get_nonexistent(self):
        from backend.src.shared.core.circuit_breaker import get_circuit_breaker

        assert get_circuit_breaker("not_there") is None

    def test_list_circuit_breakers(self):
        from backend.src.shared.core.circuit_breaker import (
            CircuitBreaker,
            list_circuit_breakers,
            register_circuit_breaker,
        )

        cb1 = CircuitBreaker("cb1")
        cb2 = CircuitBreaker("cb2")
        register_circuit_breaker(cb1)
        register_circuit_breaker(cb2)
        all_cbs = list_circuit_breakers()
        assert "cb1" in all_cbs
        assert "cb2" in all_cbs

    def test_get_all_circuit_stats(self):
        from backend.src.shared.core.circuit_breaker import (
            CircuitBreaker,
            get_all_circuit_stats,
            register_circuit_breaker,
        )

        cb = CircuitBreaker("stat_test")
        register_circuit_breaker(cb)
        stats = get_all_circuit_stats()
        assert "stat_test" in stats


# ══════════════════════════════════════════════════════════════════════════════
# circuit_breaker.py - Decorator factory
# ══════════════════════════════════════════════════════════════════════════════


class TestCircuitBreakerDecorator:
    """Tests for @circuit_breaker decorator"""

    def test_decorator_sync_success(self):
        from backend.src.shared.core.circuit_breaker import circuit_breaker

        @circuit_breaker("deco_test", register=False)
        def my_func(x):
            return x + 1

        assert my_func(1) == 2
        assert hasattr(my_func, "_circuit_breaker")

    def test_decorator_failure_opens(self):
        from backend.src.shared.core.circuit_breaker import CircuitOpenError, circuit_breaker

        @circuit_breaker("deco_fail", failure_threshold=0.5, register=False)
        def fail_func():
            raise ValueError("oops")

        # 1 failure / 1 total = 100% > 50%, opens immediately
        with pytest.raises(ValueError):
            fail_func()

        # Already open, next call raises CircuitOpenError
        with pytest.raises(CircuitOpenError):
            fail_func()


# ══════════════════════════════════════════════════════════════════════════════
# exceptions.py
# ══════════════════════════════════════════════════════════════════════════════


class TestAppException:
    """Tests for AppException and subclasses"""

    def test_create_basic(self):
        from backend.src.shared.core.exceptions import AppException

        exc = AppException("ERR", "Something wrong")
        assert exc.code == "ERR"
        assert exc.message == "Something wrong"
        assert exc.status_code == 400
        assert exc.details is None

    def test_create_full(self):
        from backend.src.shared.core.exceptions import AppException

        exc = AppException("ERR", "msg", status_code=500, details={"x": 1})
        assert exc.status_code == 500
        assert exc.details == {"x": 1}

    def test_to_response(self):
        from backend.src.shared.core.exceptions import AppException

        exc = AppException("ERR", "msg")
        resp = exc.to_response("req-123")
        assert resp["code"] == "ERR"
        assert resp["message"] == "msg"
        assert resp["request_id"] == "req-123"

    def test_validation_error(self):
        from backend.src.shared.core.exceptions import ValidationError

        exc = ValidationError()
        assert exc.code == "VALIDATION_ERROR"
        assert exc.status_code == 422

    def test_validation_error_custom(self):
        from backend.src.shared.core.exceptions import ValidationError

        exc = ValidationError("bad input", "CUSTOM_VAL")
        assert exc.message == "bad input"
        assert exc.code == "CUSTOM_VAL"

    def test_not_found_error(self):
        from backend.src.shared.core.exceptions import NotFoundError

        exc = NotFoundError()
        assert exc.code == "NOT_FOUND"
        assert exc.status_code == 404

    def test_unauthorized_error(self):
        from backend.src.shared.core.exceptions import UnauthorizedError

        exc = UnauthorizedError()
        assert exc.code == "UNAUTHORIZED"
        assert exc.status_code == 401

    def test_forbidden_error(self):
        from backend.src.shared.core.exceptions import ForbiddenError

        exc = ForbiddenError()
        assert exc.code == "FORBIDDEN"
        assert exc.status_code == 403

    def test_conflict_error(self):
        from backend.src.shared.core.exceptions import ConflictError

        exc = ConflictError()
        assert exc.code == "CONFLICT"
        assert exc.status_code == 409

    def test_internal_server_error(self):
        from backend.src.shared.core.exceptions import InternalServerError

        exc = InternalServerError()
        assert exc.code == "INTERNAL_ERROR"
        assert exc.status_code == 500

    def test_custom_not_found_error(self):
        from backend.src.shared.core.exceptions import NotFoundError

        exc = NotFoundError("货品未找到", "PRODUCT_NOT_FOUND")
        assert exc.message == "货品未找到"
        assert exc.code == "PRODUCT_NOT_FOUND"


# ══════════════════════════════════════════════════════════════════════════════
# responses.py
# ══════════════════════════════════════════════════════════════════════════════


class TestApiResponse:
    """Tests for ApiResponse and helpers"""

    def test_success_default(self):
        from backend.src.shared.core.responses import success

        resp = success()
        assert resp["code"] == 200
        assert resp["status"] == "OK"
        assert resp["message"] == "请求成功"
        # data=None is stripped from dict
        assert "trace_id" in resp
        assert "timestamp" in resp

    def test_success_with_data(self):
        from backend.src.shared.core.responses import success

        resp = success(data={"id": 1}, message="创建完成")
        assert resp["code"] == 200
        assert resp["data"] == {"id": 1}
        assert resp["message"] == "创建完成"

    def test_success_custom_code(self):
        from backend.src.shared.core.responses import success

        resp = success(code=201, message="已创建")
        assert resp["code"] == 201

    def test_created(self):
        from backend.src.shared.core.responses import created

        resp = created(data={"id": 10})
        assert resp["code"] == 201
        assert resp["status"] == "CREATED"
        assert resp["message"] == "创建成功"

    def test_list_response(self):
        from backend.src.shared.core.responses import list_response

        resp = list_response(data=[{"a": 1}, {"a": 2}], total=50)
        assert resp["code"] == 200
        assert resp["data"] == [{"a": 1}, {"a": 2}]
        assert resp["total"] == 50

    def test_error_default(self):
        from backend.src.shared.core.responses import error

        resp = error()
        assert resp["code"] == 500
        assert resp["status"] == "INTERNAL_ERROR"
        assert resp["message"] == "服务器内部错误"

    def test_error_404(self):
        from backend.src.shared.core.responses import error

        resp = error(code=404, message="Not found")
        assert resp["code"] == 404
        assert resp["status"] == "NOT_FOUND"
        assert resp["message"] == "Not found"

    def test_error_401(self):
        from backend.src.shared.core.responses import error

        resp = error(code=401)
        assert resp["status"] == "UNAUTHORIZED"

    def test_error_403(self):
        from backend.src.shared.core.responses import error

        resp = error(code=403)
        assert resp["status"] == "FORBIDDEN"

    def test_error_400(self):
        from backend.src.shared.core.responses import error

        resp = error(code=400)
        assert resp["status"] == "BAD_REQUEST"

    def test_error_429(self):
        from backend.src.shared.core.responses import error

        resp = error(code=429)
        assert resp["status"] == "RATE_LIMITED"

    def test_error_unknown_code(self):
        from backend.src.shared.core.responses import error

        resp = error(code=418)
        assert resp["status"] == "INTERNAL_ERROR"

    def test_bad_request(self):
        from backend.src.shared.core.responses import bad_request

        resp = bad_request("Invalid input")
        assert resp["code"] == 400
        assert resp["message"] == "Invalid input"

    def test_unauthorized(self):
        from backend.src.shared.core.responses import unauthorized

        resp = unauthorized()
        assert resp["code"] == 401

    def test_forbidden(self):
        from backend.src.shared.core.responses import forbidden

        resp = forbidden()
        assert resp["code"] == 403

    def test_not_found(self):
        from backend.src.shared.core.responses import not_found

        resp = not_found()
        assert resp["code"] == 404

    def test_rate_limited(self):
        from backend.src.shared.core.responses import rate_limited

        resp = rate_limited()
        assert resp["code"] == 429

    def test_api_response_to_dict(self):
        from backend.src.shared.core.responses import ApiResponse

        resp = ApiResponse(code=200, data={"x": 1})
        d = resp.to_dict()
        assert d["code"] == 200
        assert d["data"] == {"x": 1}

    def test_api_response_from_dict(self):
        from backend.src.shared.core.responses import ApiResponse

        resp = ApiResponse.from_dict({"code": 201, "message": "ok", "data": None})
        assert resp.code == 201
        assert resp.message == "ok"

    def test_api_list_response(self):
        from backend.src.shared.core.responses import ApiListResponse

        resp = ApiListResponse(data=[1, 2], total=2, message="ok")
        d = resp.to_dict()
        assert d["total"] == 2

    def test_api_created_response(self):
        from backend.src.shared.core.responses import ApiCreatedResponse

        resp = ApiCreatedResponse(data={"id": 1})
        d = resp.to_dict()
        assert d["code"] == 201
        assert d["status"] == "CREATED"

    def test_response_status_enum(self):
        from backend.src.shared.core.responses import ResponseStatus

        assert ResponseStatus.OK.value == "OK"
        assert ResponseStatus.NOT_FOUND.value == "NOT_FOUND"


# ══════════════════════════════════════════════════════════════════════════════
# logs.py - Utility functions
# ══════════════════════════════════════════════════════════════════════════════


class TestLogsUtility:
    """Tests for logs.py utility functions"""

    def test_safe_json_parse_none(self):
        from backend.src.shared.core.logs import safe_json_parse

        assert safe_json_parse(None) is None

    def test_safe_json_parse_default(self):
        from backend.src.shared.core.logs import safe_json_parse

        assert safe_json_parse(None, default=[]) == []

    def test_safe_json_parse_dict(self):
        from backend.src.shared.core.logs import safe_json_parse

        assert safe_json_parse({"a": 1}) == {"a": 1}

    def test_safe_json_parse_list(self):
        from backend.src.shared.core.logs import safe_json_parse

        assert safe_json_parse([1, 2]) == [1, 2]

    def test_safe_json_parse_string(self):
        from backend.src.shared.core.logs import safe_json_parse

        assert safe_json_parse('{"a": 1}') == {"a": 1}

    def test_safe_json_parse_invalid_string(self):
        from backend.src.shared.core.logs import safe_json_parse

        assert safe_json_parse("not json") is None
        assert safe_json_parse("not json", default={}) == {}

    def test_generate_id(self):
        import uuid

        from backend.src.shared.core.logs import generate_id

        id1 = generate_id()
        id2 = generate_id()
        assert id1 != id2
        assert isinstance(id1, str)
        # Should be a valid UUID format
        uuid.UUID(id1)


# ══════════════════════════════════════════════════════════════════════════════
# events/event_bus.py
# ══════════════════════════════════════════════════════════════════════════════


class TestEventBus:
    """Tests for EventBus"""

    @pytest.fixture
    def bus(self):
        from backend.src.shared.core.events.event_bus import EventBus

        return EventBus()

    @pytest.fixture
    def sample_event(self):
        from backend.src.shared.core.events.models import DomainEvent, EventType

        return DomainEvent(
            type=EventType.BACKTEST_COMPLETED,
            aggregate_id="agg-1",
            payload={"result": 0.15},
        )

    def test_init(self, bus):
        assert len(bus._handlers) == 0

    def test_subscribe(self, bus):
        from backend.src.shared.core.events.models import EventType

        handler = MagicMock()
        bus.subscribe(EventType.BACKTEST_COMPLETED, handler)
        assert bus.get_handler_count(EventType.BACKTEST_COMPLETED) == 1

    def test_subscribe_multiple(self, bus):
        from backend.src.shared.core.events.models import EventType

        h1 = MagicMock()
        h2 = MagicMock()
        bus.subscribe(EventType.BACKTEST_COMPLETED, h1)
        bus.subscribe(EventType.BACKTEST_COMPLETED, h2)
        assert bus.get_handler_count(EventType.BACKTEST_COMPLETED) == 2

    def test_unsubscribe(self, bus):
        from backend.src.shared.core.events.models import EventType

        handler = MagicMock()
        bus.subscribe(EventType.BACKTEST_COMPLETED, handler)
        bus.unsubscribe(EventType.BACKTEST_COMPLETED, handler)
        assert bus.get_handler_count(EventType.BACKTEST_COMPLETED) == 0

    def test_unsubscribe_nonexistent(self, bus):
        from backend.src.shared.core.events.models import EventType

        handler = MagicMock()
        bus.unsubscribe(EventType.BACKTEST_COMPLETED, handler)  # no error

    def test_publish_calls_handlers(self, bus, sample_event):
        from backend.src.shared.core.events.models import EventType

        handler = MagicMock()
        bus.subscribe(EventType.BACKTEST_COMPLETED, handler)
        bus.publish(sample_event)
        handler.assert_called_once_with(sample_event)

    def test_publish_multiple_handlers(self, bus, sample_event):
        from backend.src.shared.core.events.models import EventType

        h1 = MagicMock()
        h2 = MagicMock()
        bus.subscribe(EventType.BACKTEST_COMPLETED, h1)
        bus.subscribe(EventType.BACKTEST_COMPLETED, h2)
        bus.publish(sample_event)
        h1.assert_called_once()
        h2.assert_called_once()

    def test_publish_skips_async_handler(self, bus, sample_event):
        from backend.src.shared.core.events.models import EventType

        async def async_handler(event):
            pass

        bus.subscribe(EventType.BACKTEST_COMPLETED, async_handler)
        # Should not raise - async handler is skipped in sync publish
        bus.publish(sample_event)

    def test_publish_handler_error_doesnt_stop_others(self, bus, sample_event):
        from backend.src.shared.core.events.models import EventType

        def bad_handler(event):
            raise ValueError("oops")

        good_handler = MagicMock()
        bus.subscribe(EventType.BACKTEST_COMPLETED, bad_handler)
        bus.subscribe(EventType.BACKTEST_COMPLETED, good_handler)
        bus.publish(sample_event)
        good_handler.assert_called_once()

    def test_publish_no_handlers(self, bus, sample_event):
        # should not raise
        bus.publish(sample_event)

    def test_get_handler_count(self, bus):
        from backend.src.shared.core.events.models import EventType

        assert bus.get_handler_count(EventType.BACKTEST_COMPLETED) == 0

    def test_get_stats(self, bus):
        from backend.src.shared.core.events.models import EventType

        handler = MagicMock()
        bus.subscribe(EventType.BACKTEST_COMPLETED, handler)
        stats = bus.get_stats()
        assert stats["registered_types"] == 1
        assert EventType.BACKTEST_COMPLETED.value in stats["handlers_by_type"]

    def test_clear(self, bus):
        from backend.src.shared.core.events.models import EventType

        handler = MagicMock()
        bus.subscribe(EventType.BACKTEST_COMPLETED, handler)
        bus.clear()
        assert bus.get_handler_count(EventType.BACKTEST_COMPLETED) == 0
        assert len(bus._handlers) == 0

    def test_publish_async_handler_skipped_sync(self, bus):
        from backend.src.shared.core.events.models import DomainEvent, EventType

        call_log = []

        async def async_h(event):
            call_log.append("called")

        bus.subscribe(EventType.BACKTEST_COMPLETED, async_h)
        bus.publish(DomainEvent(type=EventType.BACKTEST_COMPLETED, aggregate_id="a1", payload={}))
        # async handler not called in sync mode
        assert len(call_log) == 0


# ══════════════════════════════════════════════════════════════════════════════
# metrics.py
# ══════════════════════════════════════════════════════════════════════════════


class TestMetrics:
    """Tests for metrics module"""

    def test_normalize_path_uuid(self):
        from backend.src.shared.core.metrics import _normalize_path

        path = "/api/v1/users/123e4567-e89b-12d3-a456-426614174000/profile"
        result = _normalize_path(path)
        assert "{id}" in result
        assert "123e4567" not in result

    def test_normalize_path_numeric_id(self):
        from backend.src.shared.core.metrics import _normalize_path

        result = _normalize_path("/api/v1/items/42")
        assert result == "/api/v1/items/{id}" or "{id}" in result

    def test_normalize_path_unchanged(self):
        from backend.src.shared.core.metrics import _normalize_path

        result = _normalize_path("/api/v1/health")
        assert result == "/api/v1/health"

    def test_normalize_path_query_params(self):
        from backend.src.shared.core.metrics import _normalize_path

        _normalize_path("/api/v1/users/abc123/details?page=1")
        # Query params are NOT part of the path in the URL object, but let's test
        # that the path itself with UUID-like string stays normalized
        # Actually, let's test a numeric ID with query
        _normalize_path("/api/v1/items/123?page=1")
        # The ?page=1 won't be there since path comes from request.url.path
        # but let's test just the path
        result_path = _normalize_path("/api/v1/items/123")
        assert "{id}" in result_path

    def test_record_request(self):
        from backend.src.shared.core.metrics import record_request

        # Should not raise
        record_request("GET", "/api/v1/test", 200, 0.05)

    def test_record_request_slow(self):
        from backend.src.shared.core.metrics import record_request

        # Should trigger slow request metrics
        record_request("POST", "/api/v1/slow", 200, 2.5)

    def test_record_cache_hit(self):
        from backend.src.shared.core.metrics import record_cache_hit

        record_cache_hit("memory")

    def test_record_cache_miss(self):
        from backend.src.shared.core.metrics import record_cache_miss

        record_cache_miss("memory")

    def test_record_db_query(self):
        from backend.src.shared.core.metrics import record_db_query

        record_db_query("select", "users", 0.01)

    def test_record_db_query_error(self):
        from backend.src.shared.core.metrics import record_db_query

        record_db_query("select", "users", 0.01, error=ValueError("oops"))

    def test_record_external_api(self):
        from backend.src.shared.core.metrics import record_external_api

        record_external_api("openai", "/v1/chat", 1.5, status_code=200)

    def test_record_external_api_error(self):
        from backend.src.shared.core.metrics import record_external_api

        record_external_api("openai", "/v1/chat", 0.5, status_code=500)

    def test_init_app_metrics(self):
        from backend.src.shared.core.metrics import init_app_metrics

        init_app_metrics(version="2.0.0")

    def test_get_metrics(self):
        from backend.src.shared.core.metrics import get_metrics

        data, content_type = get_metrics()
        assert isinstance(data, bytes)
        assert len(data) > 0
        assert "text/plain" in content_type


# ══════════════════════════════════════════════════════════════════════════════
# router_registry.py - Non-import-heavy functions
# ══════════════════════════════════════════════════════════════════════════════


class TestRouterRegistry:
    """Tests for router_registry module"""

    def test_api_version(self):
        from backend.src.bootstrap.router_registry import get_api_version

        assert get_api_version() == "v1"

    def test_api_prefix(self):
        from backend.src.bootstrap.router_registry import get_api_prefix

        assert get_api_prefix() == "/api/v1"


# ══════════════════════════════════════════════════════════════════════════════
# auth.py - Utility functions (without FastAPI middleware)
# ══════════════════════════════════════════════════════════════════════════════


class TestAuthUtilities:
    """Tests for auth module utility functions"""

    def test_extract_token_from_credentials(self):
        from backend.src.shared.core.auth import _extract_token

        creds = MagicMock()
        creds.scheme = "Bearer"
        creds.credentials = "my-token"
        assert _extract_token(creds) == "my-token"

    def test_extract_token_none(self):
        from backend.src.shared.core.auth import _extract_token

        assert _extract_token(None) is None

    def test_extract_token_wrong_scheme(self):
        from backend.src.shared.core.auth import _extract_token

        creds = MagicMock()
        creds.scheme = "Basic"
        creds.credentials = "abc"
        assert _extract_token(creds) is None

    def test_extract_token_from_header_valid(self):
        from backend.src.shared.core.auth import _extract_token_from_header

        assert _extract_token_from_header("Bearer abc123") == "abc123"

    def test_extract_token_from_header_none(self):
        from backend.src.shared.core.auth import _extract_token_from_header

        assert _extract_token_from_header(None) is None
        assert _extract_token_from_header("") is None

    def test_extract_token_from_header_empty_parts(self):
        from backend.src.shared.core.auth import _extract_token_from_header

        assert _extract_token_from_header("not_bearer") is None

    def test_extract_token_from_header_missing_token(self):
        from backend.src.shared.core.auth import _extract_token_from_header

        assert _extract_token_from_header("Bearer ") is None

    def test_is_public_path(self):
        from backend.src.shared.core.auth import _is_public_path

        assert _is_public_path("/health") is True
        assert _is_public_path("/api/monitor/health") is True
        assert _is_public_path("/docs") is True
        assert _is_public_path("/openapi.json") is True

    def test_is_public_path_private(self):
        from backend.src.shared.core.auth import _is_public_path

        assert _is_public_path("/api/secret/data") is False

    def test_load_public_paths_default(self):
        # When AUTH_PUBLIC_PATHS is not set, should return defaults
        # We'll just verify the function works
        import os

        from backend.src.shared.core.auth import DEFAULT_PUBLIC_PATH_PREFIXES, _load_public_paths

        if "AUTH_PUBLIC_PATHS" not in os.environ:
            paths = _load_public_paths()
            assert paths == DEFAULT_PUBLIC_PATH_PREFIXES

    def test_validate_token_or_raise_no_token(self):
        from fastapi import HTTPException

        from backend.src.shared.core.auth import _validate_token_or_raise

        with pytest.raises(HTTPException) as exc_info:
            _validate_token_or_raise(None)
        assert exc_info.value.status_code == 401

    def test_validate_token_or_raise_empty_token(self):
        from fastapi import HTTPException

        from backend.src.shared.core.auth import _validate_token_or_raise

        with pytest.raises(HTTPException) as exc_info:
            _validate_token_or_raise("")
        assert exc_info.value.status_code == 401


# ══════════════════════════════════════════════════════════════════════════════
# monitor.py - SystemMonitor tests (mocked psutil)
# ══════════════════════════════════════════════════════════════════════════════


class TestSystemMonitor:
    """Tests for SystemMonitor with mocked psutil"""

    @pytest.fixture
    def monitor(self):
        from backend.src.shared.core.monitor import SystemMonitor

        return SystemMonitor(auto_save=False)

    def test_init(self, monitor):
        assert monitor.auto_save is False
        assert monitor.start_time > 0

    def test_should_save_false(self, monitor):
        assert monitor._should_save() is False

    @patch("backend.src.shared.core.monitor.psutil.cpu_percent")
    @patch("backend.src.shared.core.monitor.psutil.cpu_count")
    @patch("backend.src.shared.core.monitor.psutil.cpu_freq")
    def test_get_cpu_info(self, mock_freq, mock_count, mock_percent, monitor):
        mock_percent.side_effect = [45.5, [10.0, 20.0, 30.0]]  # first: scalar, second: percpu list
        mock_count.return_value = 8
        mock_freq.return_value = MagicMock(current=2400, min=800, max=3600)
        with patch("backend.src.shared.core.monitor.psutil.getloadavg", create=True, return_value=[1.0, 2.0, 3.0]):
            info = monitor.get_cpu_info()
        assert info["usage"] == 45.5
        assert info["count"] == 8
        assert info["frequency"]["current"] == 2400

    @patch("backend.src.shared.core.monitor.psutil.cpu_percent")
    @patch("backend.src.shared.core.monitor.psutil.cpu_count")
    @patch("backend.src.shared.core.monitor.psutil.cpu_freq")
    def test_get_cpu_info_error(self, mock_freq, mock_count, mock_percent, monitor):
        mock_percent.side_effect = Exception("oops")
        info = monitor.get_cpu_info()
        assert info["usage"] == 0

    @patch("backend.src.shared.core.monitor.psutil.virtual_memory")
    @patch("backend.src.shared.core.monitor.psutil.swap_memory")
    def test_get_memory_info(self, mock_swap, mock_vm, monitor):
        mock_vm.return_value = MagicMock(total=16000, available=8000, used=8000, free=4000, percent=50.0)
        mock_swap.return_value = MagicMock(total=4000, used=1000, free=3000, percent=25.0)
        info = monitor.get_memory_info()
        assert info["total"] == 16000
        assert info["percent"] == 50.0
        assert info["swap"]["percent"] == 25.0

    @patch("backend.src.shared.core.monitor.psutil.virtual_memory")
    @patch("backend.src.shared.core.monitor.psutil.swap_memory")
    def test_get_memory_info_error(self, mock_swap, mock_vm, monitor):
        mock_vm.side_effect = Exception("oops")
        info = monitor.get_memory_info()
        assert info["total"] == 0

    @patch("backend.src.shared.core.monitor.psutil.disk_partitions")
    def test_get_disk_info(self, mock_parts, monitor):
        part = MagicMock()
        part.device = "C:"
        part.mountpoint = "C:\\"
        part.fstype = "NTFS"
        usage = MagicMock()
        usage.total = 500000
        usage.used = 300000
        usage.free = 200000
        usage.percent = 60.0
        with patch("backend.src.shared.core.monitor.psutil.disk_usage", return_value=usage):
            mock_parts.return_value = [part]
            info = monitor.get_disk_info()
            assert len(info) == 1
            assert info[0]["device"] == "C:"
            assert info[0]["percent"] == 60.0

    @patch("backend.src.shared.core.monitor.psutil.disk_partitions")
    def test_get_disk_info_error(self, mock_parts, monitor):
        mock_parts.side_effect = Exception("oops")
        info = monitor.get_disk_info()
        assert info == []

    @patch("backend.src.shared.core.monitor.psutil.net_io_counters")
    def test_get_network_info(self, mock_net, monitor):
        mock_net.return_value = MagicMock(
            bytes_sent=1000, bytes_recv=2000, packets_sent=10, packets_recv=20, errin=0, errout=0, dropin=0, dropout=0
        )
        info = monitor.get_network_info()
        assert info["bytes_sent"] == 1000
        assert info["bytes_recv"] == 2000

    @patch("backend.src.shared.core.monitor.psutil.net_io_counters")
    def test_get_network_info_error(self, mock_net, monitor):
        mock_net.side_effect = Exception("oops")
        info = monitor.get_network_info()
        assert info == {}

    @patch("backend.src.shared.core.monitor.psutil.pids")
    @patch("backend.src.shared.core.monitor.psutil.Process")
    def test_get_process_info(self, mock_proc_class, mock_pids, monitor):
        mock_pids.return_value = [1, 2, 3]
        mock_proc = MagicMock()
        mock_proc.pid = 1
        mock_proc.name.return_value = "python"
        mock_proc.cpu_percent.return_value = 0.5
        mock_proc.memory_percent.return_value = 2.0
        mock_proc.memory_info.return_value = MagicMock(rss=100000, vms=200000)
        mock_proc.num_threads.return_value = 4
        mock_proc.create_time.return_value = time.time()
        mock_proc_class.return_value = mock_proc

        info = monitor.get_process_info()
        assert info["total"] == 3
        assert info["current"]["pid"] == 1
        assert info["current"]["name"] == "python"

    @patch("backend.src.shared.core.monitor.psutil.pids")
    @patch("backend.src.shared.core.monitor.psutil.Process")
    def test_get_process_info_error(self, mock_proc_class, mock_pids, monitor):
        mock_pids.side_effect = Exception("oops")
        info = monitor.get_process_info()
        assert info["total"] == 0

    @patch("backend.src.shared.core.monitor.psutil.boot_time")
    def test_get_system_info(self, mock_boot, monitor):
        mock_boot.return_value = time.time() - 3600  # booted 1 hour ago
        info = monitor.get_system_info()
        assert "platform" in info
        assert "hostname" in info
        assert "python_version" in info
        assert info["uptime_seconds"] > 0

    @patch("backend.src.shared.core.monitor.psutil.boot_time")
    def test_get_system_info_error(self, mock_boot, monitor):
        mock_boot.side_effect = Exception("oops")
        info = monitor.get_system_info()
        assert info == {}

    @patch.object(
        __import__("backend.src.shared.core.monitor", fromlist=["SystemMonitor"]).SystemMonitor,
        "get_cpu_info",
        return_value={"usage": 95.0, "count": 4, "frequency": {"current": 0}, "per_cpu": [], "load_average": []},
    )
    @patch.object(
        __import__("backend.src.shared.core.monitor", fromlist=["SystemMonitor"]).SystemMonitor,
        "get_memory_info",
        return_value={"total": 100, "available": 5, "used": 95, "free": 5, "percent": 95.0, "swap": {}},
    )
    @patch.object(
        __import__("backend.src.shared.core.monitor", fromlist=["SystemMonitor"]).SystemMonitor,
        "get_disk_info",
        return_value=[
            {
                "device": "/dev/sda1",
                "mountpoint": "/",
                "fstype": "ext4",
                "total": 100,
                "used": 95,
                "free": 5,
                "percent": 95.0,
            }
        ],
    )
    def test_health_check_critical(self, mock_disk, mock_mem, mock_cpu, monitor):
        result = monitor.health_check()
        assert result["status"] == "critical"
        assert len(result["issues"]) >= 1

    @patch.object(
        __import__("backend.src.shared.core.monitor", fromlist=["SystemMonitor"]).SystemMonitor,
        "get_cpu_info",
        return_value={"usage": 50.0, "count": 4, "frequency": {"current": 0}, "per_cpu": [], "load_average": []},
    )
    @patch.object(
        __import__("backend.src.shared.core.monitor", fromlist=["SystemMonitor"]).SystemMonitor,
        "get_memory_info",
        return_value={"total": 100, "available": 60, "used": 40, "free": 60, "percent": 40.0, "swap": {}},
    )
    @patch.object(
        __import__("backend.src.shared.core.monitor", fromlist=["SystemMonitor"]).SystemMonitor,
        "get_disk_info",
        return_value=[
            {
                "device": "/dev/sda1",
                "mountpoint": "/",
                "fstype": "ext4",
                "total": 100,
                "used": 40,
                "free": 60,
                "percent": 40.0,
            }
        ],
    )
    def test_health_check_healthy(self, mock_disk, mock_mem, mock_cpu, monitor):
        result = monitor.health_check()
        assert result["status"] == "healthy"
        assert len(result["issues"]) == 0

    def test_health_check_error(self, monitor):
        with patch.object(monitor, "get_cpu_info", side_effect=Exception("boom")):
            result = monitor.health_check()
            assert result["status"] == "error"
            assert len(result["issues"]) >= 1

    @patch.object(
        __import__("backend.src.shared.core.monitor", fromlist=["SystemMonitor"]).SystemMonitor,
        "get_cpu_info",
        return_value={"usage": 85.0, "count": 4, "frequency": {"current": 0}, "per_cpu": [], "load_average": []},
    )
    @patch.object(
        __import__("backend.src.shared.core.monitor", fromlist=["SystemMonitor"]).SystemMonitor,
        "get_memory_info",
        return_value={"total": 100, "available": 15, "used": 85, "free": 15, "percent": 85.0, "swap": {}},
    )
    @patch.object(
        __import__("backend.src.shared.core.monitor", fromlist=["SystemMonitor"]).SystemMonitor,
        "get_disk_info",
        return_value=[
            {
                "device": "/dev/sda1",
                "mountpoint": "/",
                "fstype": "ext4",
                "total": 100,
                "used": 85,
                "free": 15,
                "percent": 85.0,
            }
        ],
    )
    def test_health_check_warning(self, mock_disk, mock_mem, mock_cpu, monitor):
        result = monitor.health_check()
        assert result["status"] in ("warning", "critical")

    @patch.object(
        __import__("backend.src.shared.core.monitor", fromlist=["SystemMonitor"]).SystemMonitor,
        "get_cpu_info",
        return_value={"usage": 50.0, "count": 4, "frequency": {"current": 0}, "per_cpu": [], "load_average": []},
    )
    @patch.object(
        __import__("backend.src.shared.core.monitor", fromlist=["SystemMonitor"]).SystemMonitor,
        "get_memory_info",
        return_value={"total": 100, "available": 50, "used": 50, "free": 50, "percent": 50.0, "swap": {}},
    )
    @patch.object(
        __import__("backend.src.shared.core.monitor", fromlist=["SystemMonitor"]).SystemMonitor,
        "get_disk_info",
        return_value=[],
    )
    @patch.object(
        __import__("backend.src.shared.core.monitor", fromlist=["SystemMonitor"]).SystemMonitor,
        "get_system_info",
        return_value={},
    )
    @patch.object(
        __import__("backend.src.shared.core.monitor", fromlist=["SystemMonitor"]).SystemMonitor,
        "get_network_info",
        return_value={},
    )
    @patch.object(
        __import__("backend.src.shared.core.monitor", fromlist=["SystemMonitor"]).SystemMonitor,
        "get_process_info",
        return_value={"total": 0, "current": {}},
    )
    def test_get_all_metrics_no_save(self, mock_proc, mock_net, mock_sys, mock_disk, mock_mem, mock_cpu, monitor):
        metrics = monitor.get_all_metrics()
        assert "timestamp" in metrics
        assert "cpu" in metrics
        assert "memory" in metrics
        assert "disk" in metrics


# ══════════════════════════════════════════════════════════════════════════════
# gateway_manager.py - GatewaySession and stateless helpers
# ══════════════════════════════════════════════════════════════════════════════


class TestGatewaySession:
    """Tests for GatewaySession dataclass"""

    def test_create_default(self):
        from backend.src.bootstrap.gateway_manager import GatewaySession

        session = GatewaySession(gateway_key="test-key", exchange="QMT")
        assert session.gateway_key == "test-key"
        assert session.exchange == "QMT"
        assert session.status == "idle"
        assert session.is_connected is False

    def test_is_connected_running(self):
        from backend.src.bootstrap.gateway_manager import GatewaySession

        session = GatewaySession(gateway_key="key", exchange="QMT", status="running")
        mock_easyxt = MagicMock()
        mock_easyxt.trade.is_connected = True
        session.easyxt = mock_easyxt
        assert session.is_connected is True

    def test_is_connected_disconnected(self):
        from backend.src.bootstrap.gateway_manager import GatewaySession

        session = GatewaySession(gateway_key="key", exchange="QMT", status="running")
        mock_easyxt = MagicMock()
        mock_easyxt.trade.is_connected = False
        session.easyxt = mock_easyxt
        assert session.is_connected is False

    def test_is_connected_error(self):
        from backend.src.bootstrap.gateway_manager import GatewaySession

        session = GatewaySession(gateway_key="key", exchange="QMT", status="error")
        assert session.is_connected is False


class TestGatewayManagerHelpers:
    """Tests for GatewayManager helper methods"""

    def test_normalize_connect_error_engine_unavailable(self):
        from backend.src.bootstrap.gateway_manager import GATEWAY_ENGINE_UNAVAILABLE_MESSAGE, GatewayManager

        result = GatewayManager._normalize_connect_error("QMT", Exception("engine unavailable"))
        assert result == GATEWAY_ENGINE_UNAVAILABLE_MESSAGE

    def test_normalize_connect_error_chinese(self):
        from backend.src.bootstrap.gateway_manager import GATEWAY_ENGINE_UNAVAILABLE_MESSAGE, GatewayManager

        result = GatewayManager._normalize_connect_error("QMT", Exception("引擎不可用"))
        assert result == GATEWAY_ENGINE_UNAVAILABLE_MESSAGE

    def test_normalize_connect_error_empty(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        result = GatewayManager._normalize_connect_error("QMT", Exception(""))
        assert "QMT Gateway 连接失败" in result

    def test_normalize_qmt_path_normal(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        path = "/path/to/qmt"
        assert GatewayManager._normalize_qmt_path(path) == path

    def test_normalize_qmt_path_bin_x64(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        path = "/my/qmt/bin.x64"
        assert GatewayManager._normalize_qmt_path(path) == "/my/qmt/bin.x64"

    def test_normalize_qmt_path_exe(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        path = "/my/qmt/xtquant.exe"
        result = GatewayManager._normalize_qmt_path(path)
        assert ".exe" not in result or result.endswith("xtquant")

    def test_get_asset_type(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager._get_asset_type("QMT") == "股票"
        assert GatewayManager._get_asset_type("CTP") == "期货"
        assert GatewayManager._get_asset_type("BINANCE") == "加密货币"
        assert GatewayManager._get_asset_type("UNKNOWN") == "其他"

    def test_build_health_info(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(
            gateway_key="key1",
            exchange="QMT",
            account_id="acc1",
            strategy_name="strat1",
            status="running",
        )
        info = GatewayManager.build_health_info(session)
        assert info["gateway_key"] == "key1"
        assert info["state"] == "running"
        assert "is_healthy" in info

    def test_build_health_info_disconnected(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager, GatewaySession

        session = GatewaySession(gateway_key="key1", exchange="QMT", status="error")
        info = GatewayManager.build_health_info(session)
        assert info["is_healthy"] is False

    def test_get_now_ts(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        ts = GatewayManager.get_now_ts()
        assert isinstance(ts, float)
        assert ts > 0

    def test_get_session_missing(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager.get_session("nonexistent") is None

    def test_list_sessions_empty(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        sessions = GatewayManager.list_sessions()
        assert isinstance(sessions, list)

    def test_require_session_missing(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        with pytest.raises(ValueError, match="Gateway 不存在"):
            GatewayManager._require_session("nonexistent")

    def test_normalize_qmt_path_empty(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager._normalize_qmt_path("") == ""
        assert GatewayManager._normalize_qmt_path(None) == ""

    def test_normalize_qmt_path_quotes(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        assert GatewayManager._normalize_qmt_path('"/path"') == "/path"

    def test_normalize_qmt_path_bin_x64_deep(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        path = "/my/qmt/bin.x64/extra/stuff"
        result = GatewayManager._normalize_qmt_path(path)
        assert result == "/my/qmt/bin.x64"

    def test_normalize_connect_error_generic(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        # "连接 QMT 失败" has uppercase QMT, direct containment check is "连接 qmt 失败" (lowercase)
        # so it falls through to return the message as-is
        result = GatewayManager._normalize_connect_error("QMT", Exception("连接 QMT 失败"))
        assert result == "连接 QMT 失败"

    def test_normalize_connect_error_none(self):
        from backend.src.bootstrap.gateway_manager import GatewayManager

        # Exception(None) → str(None) → "None"
        result = GatewayManager._normalize_connect_error("QMT", Exception(None))
        assert result == "None"
