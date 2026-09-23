"""
core/cache.py 全面测试

覆盖现有 test_cache.py 和 test_cache_advanced.py 未覆盖的：
- CACHE_TTL_PROFILES 分级配置
- RedisCache 各方法（使用 mock Redis 客户端）
- CacheManager 批量操作 (get_many, set_many)
- CacheManager 命名空间管理 (clear_namespace, get_namespace_keys, keys)
- async_cached 异步缓存装饰器
- MemoryCache.keys() 方法
- 线程安全与边界场景
"""

import asyncio
import json
import threading
import time
from unittest.mock import MagicMock

import pytest

from backend.src.shared.core.cache import (
    CACHE_TTL_PROFILES,
    CacheManager,
    MemoryCache,
    RedisCache,
)

# ══════════════════════════════════════════════════════════════════════════════
# CACHE_TTL_PROFILES 分级配置测试
# ══════════════════════════════════════════════════════════════════════════════


class TestCacheTTLProfiles:
    """CACHE_TTL_PROFILES TTL 分级配置测试"""

    def test_hot_profile(self):
        """热点数据 30 秒"""
        assert CACHE_TTL_PROFILES["hot"] == 30

    def test_warm_profile(self):
        """温热数据 5 分钟"""
        assert CACHE_TTL_PROFILES["warm"] == 300

    def test_cool_profile(self):
        """冷却数据 30 分钟"""
        assert CACHE_TTL_PROFILES["cool"] == 1800

    def test_cold_profile(self):
        """冷数据 2 小时"""
        assert CACHE_TTL_PROFILES["cold"] == 7200

    def test_frozen_profile(self):
        """冻结数据 24 小时"""
        assert CACHE_TTL_PROFILES["frozen"] == 86400

    def test_all_profiles_exist(self):
        """所有预定义 profile 都存在"""
        expected = {"hot", "warm", "cool", "cold", "frozen"}
        assert set(CACHE_TTL_PROFILES.keys()) == expected

    def test_profiles_ordered_by_duration(self):
        """TTL 按热度递增"""
        durations = list(CACHE_TTL_PROFILES.values())
        for i in range(len(durations) - 1):
            assert durations[i] < durations[i + 1]


# ══════════════════════════════════════════════════════════════════════════════
# MemoryCache 深度测试
# ══════════════════════════════════════════════════════════════════════════════


class TestMemoryCacheKeys:
    """MemoryCache.keys() 方法测试"""

    def test_keys_empty(self):
        """空缓存 keys 返回空列表"""
        cache = MemoryCache(max_size=10, ttl=60)
        assert cache.keys() == []

    def test_keys_returns_all_valid(self):
        """keys 返回所有有效 key"""
        cache = MemoryCache(max_size=10, ttl=60)
        cache.set("key1", "v1")
        cache.set("key2", "v2")
        cache.set("key3", "v3")
        keys = cache.keys()
        assert set(keys) == {"key1", "key2", "key3"}

    def test_keys_excludes_expired(self):
        """keys 不包含已过期的 key"""
        cache = MemoryCache(max_size=10, ttl=1)
        cache.set("short", "v1", ttl=1)
        cache.set("long", "v2", ttl=60)
        time.sleep(1.1)
        keys = cache.keys()
        assert "long" in keys
        assert "short" not in keys

    def test_keys_after_delete(self):
        """删除后 keys 不包含该 key"""
        cache = MemoryCache(max_size=10, ttl=60)
        cache.set("key1", "v1")
        cache.set("key2", "v2")
        cache.delete("key1")
        keys = cache.keys()
        assert "key1" not in keys
        assert "key2" in keys

    def test_keys_after_clear(self):
        """清空后 keys 返回空列表"""
        cache = MemoryCache(max_size=10, ttl=60)
        cache.set("key1", "v1")
        cache.set("key2", "v2")
        cache.clear()
        assert cache.keys() == []


class TestMemoryCacheEdgeCases:
    """MemoryCache 边界场景测试"""

    def test_overwrite_existing_key(self):
        """覆盖已有 key"""
        cache = MemoryCache(max_size=10, ttl=60)
        cache.set("key", "v1")
        cache.set("key", "v2")
        assert cache.get("key") == "v2"

    def test_overwrite_does_not_increase_size(self):
        """覆盖不增加缓存大小"""
        cache = MemoryCache(max_size=10, ttl=60)
        cache.set("key", "v1")
        cache.set("key", "v2")
        stats = cache.get_stats()
        assert stats["size"] == 1

    def test_custom_ttl_overrides_default(self):
        """自定义 TTL 覆盖默认 TTL"""
        cache = MemoryCache(max_size=10, ttl=60)
        cache.set("short", "v1", ttl=1)
        cache.set("long", "v2", ttl=60)

        assert cache.get("short") == "v1"
        time.sleep(1.1)
        assert cache.get("short") is None
        assert cache.get("long") == "v2"

    def test_max_size_one(self):
        """容量为 1 的缓存"""
        cache = MemoryCache(max_size=1, ttl=60)
        cache.set("a", 1)
        cache.set("b", 2)
        assert cache.get("a") is None
        assert cache.get("b") == 2

    def test_get_updates_lru_order(self):
        """get 更新 LRU 顺序"""
        cache = MemoryCache(max_size=2, ttl=60)
        cache.set("a", 1)
        cache.set("b", 2)
        # 访问 a 使其成为最近使用
        cache.get("a")
        # 添加 c 应淘汰 b（LRU）
        cache.set("c", 3)
        assert cache.get("a") == 1
        assert cache.get("b") is None
        assert cache.get("c") == 3

    def test_delete_nonexistent_key(self):
        """删除不存在的 key 不抛异常"""
        cache = MemoryCache(max_size=10, ttl=60)
        cache.delete("nonexistent")  # 不应抛异常

    def test_clear_empty_cache(self):
        """清空空缓存不抛异常"""
        cache = MemoryCache(max_size=10, ttl=60)
        cache.clear()  # 不应抛异常

    def test_stats_reflect_size(self):
        """统计反映当前大小"""
        cache = MemoryCache(max_size=10, ttl=60)
        for i in range(5):
            cache.set(f"key{i}", i)
        stats = cache.get_stats()
        assert stats["size"] == 5
        assert stats["max_size"] == 10

    def test_thread_safe_concurrent_access(self):
        """线程安全的并发访问"""
        cache = MemoryCache(max_size=1000, ttl=60)
        errors = []

        def writer():
            try:
                for i in range(100):
                    cache.set(f"writer_{threading.current_thread().ident}_{i}", i)
            except Exception as e:
                errors.append(e)

        def reader():
            try:
                for i in range(100):
                    cache.get(f"writer_{threading.current_thread().ident}_{i}")
            except Exception as e:
                errors.append(e)

        threads = []
        for _ in range(5):
            threads.append(threading.Thread(target=writer))
            threads.append(threading.Thread(target=reader))

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert errors == []


# ══════════════════════════════════════════════════════════════════════════════
# RedisCache 测试（使用 mock Redis）
# ══════════════════════════════════════════════════════════════════════════════


class TestRedisCacheWithMock:
    """RedisCache 使用 mock Redis 客户端测试"""

    @pytest.fixture
    def mock_redis_client(self):
        """Mock Redis 客户端"""
        client = MagicMock()
        client.ping.return_value = True
        client.get.return_value = None
        client.setex.return_value = True
        client.delete.return_value = 1
        client.scan.return_value = (0, [])
        client.info.return_value = {"used_memory_human": "1M"}
        return client

    @pytest.fixture
    def redis_cache_with_mock(self, mock_redis_client):
        """创建使用 mock Redis 的 RedisCache"""
        cache = RedisCache(url="redis://localhost:6379", ttl=300, key_prefix="test:")
        cache._client = mock_redis_client
        cache._available = True
        return cache

    def test_is_available_true(self, redis_cache_with_mock):
        """Redis 可用时 is_available 为 True"""
        assert redis_cache_with_mock.is_available is True

    def test_full_key_generation(self, redis_cache_with_mock):
        """完整 key 生成包含 prefix"""
        full_key = redis_cache_with_mock._full_key("mykey")
        assert full_key == "test:mykey"

    def test_get_existing_key(self, redis_cache_with_mock, mock_redis_client):
        """get 已存在的 key"""
        mock_redis_client.get.return_value = json.dumps({"value": 42})
        result = redis_cache_with_mock.get("mykey")
        assert result == {"value": 42}
        mock_redis_client.get.assert_called_once_with("test:mykey")

    def test_get_nonexistent_key(self, redis_cache_with_mock, mock_redis_client):
        """get 不存在的 key 返回 None"""
        mock_redis_client.get.return_value = None
        result = redis_cache_with_mock.get("nonexistent")
        assert result is None

    def test_get_invalid_json(self, redis_cache_with_mock, mock_redis_client):
        """get 无效 JSON 返回 None"""
        mock_redis_client.get.return_value = b"invalid json"
        result = redis_cache_with_mock.get("badkey")
        assert result is None

    def test_set_value(self, redis_cache_with_mock, mock_redis_client):
        """set 值"""
        result = redis_cache_with_mock.set("key", {"data": "value"})
        assert result is True
        mock_redis_client.setex.assert_called_once()
        args = mock_redis_client.setex.call_args[0]
        assert args[0] == "test:key"

    def test_set_with_custom_ttl(self, redis_cache_with_mock, mock_redis_client):
        """set 自定义 TTL"""
        redis_cache_with_mock.set("key", "value", ttl=600)
        args = mock_redis_client.setex.call_args[0]
        assert args[1] == 600

    def test_delete_key(self, redis_cache_with_mock, mock_redis_client):
        """delete key"""
        result = redis_cache_with_mock.delete("key")
        assert result is True
        mock_redis_client.delete.assert_called_once_with("test:key")

    def test_clear_all(self, redis_cache_with_mock, mock_redis_client):
        """clear 清空所有"""
        mock_redis_client.scan.side_effect = [(1, ["test:k1", "test:k2"]), (0, [])]
        result = redis_cache_with_mock.clear()
        assert result is True
        assert mock_redis_client.delete.call_count == 1

    def test_get_many(self, redis_cache_with_mock, mock_redis_client):
        """get_many 批量获取"""
        pipe = MagicMock()
        pipe.get.return_value = pipe
        pipe.execute.return_value = [
            json.dumps({"v": 1}),
            None,
            json.dumps({"v": 3}),
        ]
        mock_redis_client.pipeline.return_value = pipe

        result = redis_cache_with_mock.get_many(["k1", "k2", "k3"])
        assert result["k1"] == {"v": 1}
        assert result["k2"] is None
        assert result["k3"] == {"v": 3}

    def test_set_many(self, redis_cache_with_mock, mock_redis_client):
        """set_many 批量设置"""
        pipe = MagicMock()
        pipe.setex.return_value = pipe
        pipe.execute.return_value = [True, True]
        mock_redis_client.pipeline.return_value = pipe

        result = redis_cache_with_mock.set_many({"k1": "v1", "k2": "v2"})
        assert result is True
        assert pipe.setex.call_count == 2

    def test_clear_namespace(self, redis_cache_with_mock, mock_redis_client):
        """clear_namespace 清空命名空间"""
        mock_redis_client.scan.side_effect = [(1, ["test:ns:k1"]), (0, [])]
        deleted = redis_cache_with_mock.clear_namespace("ns")
        assert deleted == 1

    def test_get_namespace_keys(self, redis_cache_with_mock, mock_redis_client):
        """get_namespace_keys 获取命名空间 key"""
        mock_redis_client.scan.side_effect = [(1, ["test:ns:k1", "test:ns:k2"]), (0, [])]
        keys = redis_cache_with_mock.get_namespace_keys("ns")
        assert len(keys) == 2
        assert "test:ns:k1" in keys

    def test_get_namespace_keys_empty_namespace(self, redis_cache_with_mock, mock_redis_client):
        """get_namespace_keys 空命名空间"""
        mock_redis_client.scan.side_effect = [(0, ["test:k1", "test:k2"])]
        keys = redis_cache_with_mock.get_namespace_keys("")
        assert len(keys) == 2

    def test_get_stats(self, redis_cache_with_mock, mock_redis_client):
        """get_stats 统计信息"""
        mock_redis_client.scan.return_value = (0, ["test:k1", "test:k2", "test:k3"])
        mock_redis_client.info.return_value = {"used_memory_human": "5M"}

        stats = redis_cache_with_mock.get_stats()
        assert stats["available"] is True
        assert stats["size"] == 3
        assert stats["used_memory_human"] == "5M"

    def test_get_stats_error_returns_unavailable(self, redis_cache_with_mock, mock_redis_client):
        """get_stats 出错时返回不可用"""
        mock_redis_client.scan.side_effect = Exception("Redis error")
        stats = redis_cache_with_mock.get_stats()
        assert stats["available"] is False
        assert stats["size"] == 0

    def test_set_error_returns_false(self, redis_cache_with_mock, mock_redis_client):
        """set 出错时返回 False"""
        mock_redis_client.setex.side_effect = Exception("Redis error")
        result = redis_cache_with_mock.set("key", "value")
        assert result is False

    def test_delete_error_returns_false(self, redis_cache_with_mock, mock_redis_client):
        """delete 出错时返回 False"""
        mock_redis_client.delete.side_effect = Exception("Redis error")
        result = redis_cache_with_mock.delete("key")
        assert result is False

    def test_get_many_error_returns_none(self, redis_cache_with_mock, mock_redis_client):
        """get_many 出错时返回 None 值"""
        mock_redis_client.pipeline.side_effect = Exception("Redis error")
        result = redis_cache_with_mock.get_many(["k1", "k2"])
        assert result == {"k1": None, "k2": None}

    def test_set_many_error_returns_false(self, redis_cache_with_mock, mock_redis_client):
        """set_many 出错时返回 False"""
        mock_redis_client.pipeline.side_effect = Exception("Redis error")
        result = redis_cache_with_mock.set_many({"k1": "v1"})
        assert result is False

    def test_clear_error_returns_false(self, redis_cache_with_mock, mock_redis_client):
        """clear 出错时返回 False"""
        mock_redis_client.scan.side_effect = Exception("Redis error")
        result = redis_cache_with_mock.clear()
        assert result is False


class TestRedisCacheDegradation:
    """RedisCache 降级行为测试"""

    def test_no_url_returns_none(self):
        """无 URL 时 get 返回 None"""
        cache = RedisCache(url="", ttl=300)
        assert cache.get("any") is None

    def test_no_url_set_returns_false(self):
        """无 URL 时 set 返回 False"""
        cache = RedisCache(url="", ttl=300)
        assert cache.set("key", "value") is False

    def test_no_url_delete_returns_false(self):
        """无 URL 时 delete 返回 False"""
        cache = RedisCache(url="", ttl=300)
        assert cache.delete("key") is False

    def test_no_url_clear_returns_false(self):
        """无 URL 时 clear 返回 False"""
        cache = RedisCache(url="", ttl=300)
        assert cache.clear() is False

    def test_no_url_get_many_returns_none(self):
        """无 URL 时 get_many 返回 None 值"""
        cache = RedisCache(url="", ttl=300)
        result = cache.get_many(["k1", "k2"])
        assert result == {"k1": None, "k2": None}

    def test_no_url_set_many_returns_false(self):
        """无 URL 时 set_many 返回 False"""
        cache = RedisCache(url="", ttl=300)
        assert cache.set_many({"k1": "v1"}) is False

    def test_no_url_clear_namespace_returns_zero(self):
        """无 URL 时 clear_namespace 返回 0"""
        cache = RedisCache(url="", ttl=300)
        assert cache.clear_namespace("ns") == 0

    def test_no_url_get_namespace_keys_returns_empty(self):
        """无 URL 时 get_namespace_keys 返回空列表"""
        cache = RedisCache(url="", ttl=300)
        assert cache.get_namespace_keys("ns") == []

    def test_no_url_get_stats_unavailable(self):
        """无 URL 时 get_stats 返回不可用"""
        cache = RedisCache(url="", ttl=300)
        stats = cache.get_stats()
        assert stats["available"] is False
        assert stats["size"] == 0

    def test_no_url_is_available_false(self):
        """无 URL 时 is_available 为 False"""
        cache = RedisCache(url="", ttl=300)
        assert cache.is_available is False

    def test_invalid_url_is_available_false(self):
        """无效 URL 时 is_available 为 False"""
        cache = RedisCache(url="redis://invalid-host:9999", ttl=300)
        # 首次访问会尝试连接
        assert cache.get("key") is None
        assert cache.is_available is False


# ══════════════════════════════════════════════════════════════════════════════
# CacheManager 批量操作测试
# ══════════════════════════════════════════════════════════════════════════════


class TestCacheManagerGetMany:
    """CacheManager.get_many 批量获取测试"""

    def test_get_many_all_l1_hits(self):
        """全部 L1 命中"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})
        cm.set("k1", "v1")
        cm.set("k2", "v2")
        cm.set("k3", "v3")

        result = cm.get_many(["k1", "k2", "k3"])
        assert result["k1"] == "v1"
        assert result["k2"] == "v2"
        assert result["k3"] == "v3"
        assert cm.l1_hit == 3

    def test_get_many_partial_l1_hit(self):
        """部分 L1 命中"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})
        cm.set("k1", "v1")
        cm.set("k3", "v3")

        result = cm.get_many(["k1", "k2", "k3"])
        assert result["k1"] == "v1"
        assert result["k2"] is None
        assert result["k3"] == "v3"

    def test_get_many_all_miss(self):
        """全部未命中"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})
        result = cm.get_many(["missing1", "missing2"])
        assert result["missing1"] is None
        assert result["missing2"] is None

    def test_get_many_empty_list(self):
        """空列表"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})
        result = cm.get_many([])
        assert result == {}

    def test_get_many_disabled(self):
        """禁用缓存时返回 None 值"""
        cm = CacheManager(config={"cache": {"enable_cache": False}})
        result = cm.get_many(["k1", "k2"])
        assert result == {"k1": None, "k2": None}

    def test_get_many_with_l2_fill_back(self):
        """L1 未命中 L2 回填"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})

        # Mock L2
        mock_l2 = MagicMock()
        mock_l2.is_available = True
        mock_l2.default_ttl = 300
        mock_l2.get_many.return_value = {"k2": "v2_from_l2"}
        cm._l2 = mock_l2

        cm.set("k1", "v1")

        result = cm.get_many(["k1", "k2"])
        assert result["k1"] == "v1"
        assert result["k2"] == "v2_from_l2"

        # 验证 L2 回填到 L1
        assert cm._l1.get("k2") == "v2_from_l2"


class TestCacheManagerSetMany:
    """CacheManager.set_many 批量设置测试"""

    def test_set_many_basic(self):
        """批量设置"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})
        result = cm.set_many({"k1": "v1", "k2": "v2", "k3": "v3"})
        assert result is True
        assert cm.get("k1") == "v1"
        assert cm.get("k2") == "v2"
        assert cm.get("k3") == "v3"

    def test_set_many_empty(self):
        """空字典批量设置"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})
        result = cm.set_many({})
        assert result is True

    def test_set_many_disabled(self):
        """禁用缓存时返回 False"""
        cm = CacheManager(config={"cache": {"enable_cache": False}})
        result = cm.set_many({"k1": "v1"})
        assert result is False

    def test_set_many_with_custom_ttl(self):
        """自定义 TTL 批量设置"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})
        cm.set_many({"k1": "v1"}, ttl=1)
        assert cm.get("k1") == "v1"
        time.sleep(1.1)
        assert cm.get("k1") is None

    def test_set_many_with_l2(self):
        """批量设置同时写入 L2"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})

        mock_l2 = MagicMock()
        mock_l2.is_available = True
        mock_l2.default_ttl = 3600
        cm._l2 = mock_l2

        cm.set_many({"k1": "v1", "k2": "v2"})
        mock_l2.set_many.assert_called_once()


# ══════════════════════════════════════════════════════════════════════════════
# CacheManager 命名空间管理测试
# ══════════════════════════════════════════════════════════════════════════════


class TestCacheManagerNamespace:
    """CacheManager 命名空间管理测试"""

    def test_clear_namespace_no_l2(self):
        """无 L2 时 clear_namespace 返回 0"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})
        result = cm.clear_namespace("ns")
        assert result == 0

    def test_clear_namespace_with_l2(self):
        """有 L2 时 clear_namespace 调用 L2"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})

        mock_l2 = MagicMock()
        mock_l2.is_available = True
        mock_l2.clear_namespace.return_value = 5
        cm._l2 = mock_l2

        result = cm.clear_namespace("ns")
        assert result == 5
        mock_l2.clear_namespace.assert_called_once_with("ns")

    def test_get_namespace_keys_no_l2(self):
        """无 L2 时 get_namespace_keys 返回空"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})
        result = cm.get_namespace_keys("ns")
        assert result == []

    def test_get_namespace_keys_with_l2(self):
        """有 L2 时 get_namespace_keys 调用 L2"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})

        mock_l2 = MagicMock()
        mock_l2.is_available = True
        mock_l2.get_namespace_keys.return_value = ["art:ns:k1", "art:ns:k2"]
        cm._l2 = mock_l2

        result = cm.get_namespace_keys("ns")
        assert len(result) == 2
        mock_l2.get_namespace_keys.assert_called_once_with("ns")

    def test_keys_combines_l1_and_l2(self):
        """keys 合并 L1 和 L2 的 key"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})

        cm._l1.set("l1_key", "v1")

        mock_l2 = MagicMock()
        mock_l2.is_available = True
        mock_l2.get_namespace_keys.return_value = ["art:l2_key"]
        cm._l2 = mock_l2

        keys = cm.keys()
        assert "l1_key" in keys
        assert "l2_key" in keys  # prefix 被移除

    def test_keys_disabled(self):
        """禁用缓存时 keys 返回空（只有 L2 部分）"""
        cm = CacheManager(config={"cache": {"enable_cache": False}})

        mock_l2 = MagicMock()
        mock_l2.is_available = True
        mock_l2.get_namespace_keys.return_value = []
        cm._l2 = mock_l2

        keys = cm.keys()
        assert keys == []


# ══════════════════════════════════════════════════════════════════════════════
# CacheManager async_cached 装饰器测试
# ══════════════════════════════════════════════════════════════════════════════


class TestAsyncCachedDecorator:
    """async_cached 异步缓存装饰器测试"""

    @pytest.fixture(autouse=True)
    def _event_loop(self):
        """为每个测试创建独立的事件循环，兼容 Python 3.10+"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        yield loop
        loop.close()

    def test_async_cached_caches_result(self):
        """异步函数结果被缓存"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})

        call_count = 0

        @cm.async_cached(ttl=300)
        async def async_func(key: str = "default") -> str:
            nonlocal call_count
            call_count += 1
            return f"result_{key}"

        loop = asyncio.get_event_loop()
        # 第一次调用
        result1 = loop.run_until_complete(async_func(key="test"))
        assert result1 == "result_test"
        assert call_count == 1

        # 第二次调用（缓存命中）
        result2 = loop.run_until_complete(async_func(key="test"))
        assert result2 == "result_test"
        assert call_count == 1  # 未增加

    def test_async_cached_different_kwargs(self):
        """不同参数生成不同缓存"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})

        call_count = 0

        @cm.async_cached(ttl=300)
        async def async_func(param: str = "") -> str:
            nonlocal call_count
            call_count += 1
            return f"result_{param}"

        loop = asyncio.get_event_loop()
        r1 = loop.run_until_complete(async_func(param="a"))
        r2 = loop.run_until_complete(async_func(param="b"))
        assert r1 == "result_a"
        assert r2 == "result_b"
        assert call_count == 2

    def test_async_cached_disabled(self):
        """禁用缓存时每次都执行"""
        cm = CacheManager(config={"cache": {"enable_cache": False}})

        call_count = 0

        @cm.async_cached(ttl=300)
        async def async_func(key: str = "default") -> str:
            nonlocal call_count
            call_count += 1
            return f"result_{key}"

        loop = asyncio.get_event_loop()
        loop.run_until_complete(async_func(key="test"))
        loop.run_until_complete(async_func(key="test"))
        assert call_count == 2  # 每次都执行

    def test_async_cached_preserves_metadata(self):
        """异步装饰器保留函数元数据"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})

        @cm.async_cached(ttl=300)
        async def documented_async_func() -> str:
            """异步文档字符串"""
            return "result"

        assert documented_async_func.__name__ == "documented_async_func"
        assert documented_async_func.__doc__ == "异步文档字符串"

    def test_async_cached_custom_func_name(self):
        """自定义缓存函数名"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})

        call_count = 0

        @cm.async_cached(func_name="custom_async", ttl=300)
        async def some_async_func() -> int:
            nonlocal call_count
            call_count += 1
            return 42

        loop = asyncio.get_event_loop()
        r1 = loop.run_until_complete(some_async_func())
        r2 = loop.run_until_complete(some_async_func())
        assert r1 == 42
        assert r2 == 42
        assert call_count == 1

    def test_async_cached_none_not_cached(self):
        """None 结果不被缓存"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})

        call_count = 0

        @cm.async_cached(ttl=300)
        async def returns_none_async(key: str = "") -> None:
            nonlocal call_count
            call_count += 1
            return None

        loop = asyncio.get_event_loop()
        loop.run_until_complete(returns_none_async(key="test"))
        loop.run_until_complete(returns_none_async(key="test"))
        assert call_count == 2  # None 不被缓存


# ══════════════════════════════════════════════════════════════════════════════
# CacheManager 两级缓存集成测试
# ══════════════════════════════════════════════════════════════════════════════


class TestTwoTierCacheIntegration:
    """两级缓存集成测试"""

    def test_l1_miss_l2_hit_fill_back(self):
        """L1 未命中 → L2 命中 → 回填 L1"""
        cm = CacheManager(config={"cache": {"enable_cache": True, "ttl": 300}})

        mock_l2 = MagicMock()
        mock_l2.is_available = True
        mock_l2.get.return_value = "l2_value"
        mock_l2.default_ttl = 3600
        cm._l2 = mock_l2

        # L1 未命中，L2 命中
        result = cm.get("test_key")
        assert result == "l2_value"
        assert cm.l1_miss == 1
        assert cm.l2_hit == 1
        assert cm._l2_fresh_fills == 1

        # 验证 L1 被回填
        assert cm._l1.get("test_key") == "l2_value"

    def test_l1_miss_l2_miss(self):
        """L1 未命中 → L2 未命中"""
        cm = CacheManager(config={"cache": {"enable_cache": True, "ttl": 300}})

        mock_l2 = MagicMock()
        mock_l2.is_available = True
        mock_l2.get.return_value = None
        mock_l2.default_ttl = 3600
        cm._l2 = mock_l2

        result = cm.get("missing_key")
        assert result is None
        assert cm.l1_miss == 1
        assert cm.l2_miss == 1

    def test_write_through_l1_and_l2(self):
        """写入同时写 L1 和 L2"""
        cm = CacheManager(config={"cache": {"enable_cache": True, "ttl": 300}})

        mock_l2 = MagicMock()
        mock_l2.is_available = True
        mock_l2.default_ttl = 3600
        cm._l2 = mock_l2

        cm.set("key", "value")

        # L1 有值
        assert cm._l1.get("key") == "value"
        # L2 也被写入
        mock_l2.set.assert_called_once()

    def test_delete_removes_from_both_tiers(self):
        """删除同时删 L1 和 L2"""
        cm = CacheManager(config={"cache": {"enable_cache": True, "ttl": 300}})

        mock_l2 = MagicMock()
        mock_l2.is_available = True
        cm._l2 = mock_l2

        cm.set("key", "value")
        cm.delete("key")

        assert cm._l1.get("key") is None
        mock_l2.delete.assert_called_once_with("key")

    def test_clear_all_clears_both_tiers(self):
        """clear_all 清空两级缓存"""
        cm = CacheManager(config={"cache": {"enable_cache": True, "ttl": 300}})

        mock_l2 = MagicMock()
        mock_l2.is_available = True
        cm._l2 = mock_l2

        cm.set("k1", "v1")
        cm.set("k2", "v2")
        cm.clear_all()

        assert cm._l1.get("k1") is None
        assert cm._l1.get("k2") is None
        mock_l2.clear.assert_called_once()


# ══════════════════════════════════════════════════════════════════════════════
# CacheManager 统计与配置测试
# ══════════════════════════════════════════════════════════════════════════════


class TestCacheManagerStatsComprehensive:
    """CacheManager 统计信息综合测试"""

    def test_stats_l1_hit_rate(self):
        """L1 命中率计算"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})
        cm.set("k1", "v1")
        cm.get("k1")  # hit
        cm.get("k1")  # hit
        cm.get("missing")  # miss

        stats = cm.get_stats()
        assert stats["l1"]["hit_count"] == 2
        assert stats["l1"]["miss_count"] == 1
        assert stats["l1"]["hit_rate"] == pytest.approx(66.67, abs=0.1)

    def test_stats_l2_counters(self):
        """L2 计数器"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})

        mock_l2 = MagicMock()
        mock_l2.is_available = True
        mock_l2.get.return_value = None
        mock_l2.default_ttl = 3600
        cm._l2 = mock_l2

        cm.get("missing")  # L1 miss, L2 miss

        stats = cm.get_stats()
        assert stats["l2"]["hit_count"] == 0
        assert stats["l2"]["miss_count"] == 1

    def test_stats_disabled(self):
        """禁用缓存的统计"""
        cm = CacheManager(config={"cache": {"enable_cache": False}})
        stats = cm.get_stats()
        assert stats["enabled"] is False

    def test_stats_l2_unavailable(self):
        """L2 不可用时的统计"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})
        stats = cm.get_stats()
        assert stats["l2"]["available"] is False

    def test_stats_l2_fresh_fills(self):
        """L2 回填计数"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})

        mock_l2 = MagicMock()
        mock_l2.is_available = True
        mock_l2.get.return_value = "value"
        mock_l2.default_ttl = 3600
        cm._l2 = mock_l2

        cm.get("key")  # L1 miss → L2 hit → fill back

        stats = cm.get_stats()
        assert stats["l2"]["fresh_fills"] == 1

    def test_stats_no_requests(self):
        """无请求时命中率 0"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})
        stats = cm.get_stats()
        assert stats["l1"]["hit_rate"] == 0.0

    def test_stats_l1_size_after_eviction(self):
        """淘汰后 size 不超限"""
        cm = CacheManager(config={"cache": {"enable_cache": True, "memory_cache_size": 3}})
        for i in range(5):
            cm.set(f"key{i}", i)

        stats = cm.get_stats()
        assert stats["l1"]["size"] <= 3


class TestCacheManagerConfig:
    """CacheManager 配置测试"""

    def test_custom_memory_cache_size(self):
        """自定义内存缓存大小"""
        cm = CacheManager(config={"cache": {"enable_cache": True, "memory_cache_size": 50}})
        assert cm._l1.max_size == 50

    def test_custom_ttl(self):
        """自定义 TTL"""
        cm = CacheManager(config={"cache": {"enable_cache": True, "ttl": 600}})
        assert cm.ttl == 600

    def test_custom_key_prefix(self):
        """自定义 key prefix"""
        cm = CacheManager(config={"cache": {"enable_cache": True, "key_prefix": "myapp:"}})
        key = cm._generate_cache_key("func", param="value")
        assert key.startswith("myapp:")

    def test_custom_redis_ttl(self):
        """自定义 Redis TTL"""
        cm = CacheManager(
            config={"cache": {"enable_cache": True, "redis_url": "redis://localhost:6379", "redis_ttl": 7200}}
        )
        assert cm._l2.default_ttl == 7200

    def test_default_config(self):
        """默认配置"""
        cm = CacheManager()
        assert cm.enabled is True
        assert cm.ttl == 300
        assert cm._l1.max_size == 1000

    def test_none_config(self):
        """None 配置使用默认值"""
        cm = CacheManager(config=None)
        assert cm.enabled is True

    def test_empty_config(self):
        """空配置字典"""
        cm = CacheManager(config={})
        assert cm.enabled is True

    def test_redis_url_with_password(self):
        """带密码的 Redis URL"""
        cm = CacheManager(config={"cache": {"enable_cache": True, "redis_url": "redis://:password@localhost:6379"}})
        assert cm._l2 is not None

    def test_redis_url_empty_string(self):
        """空字符串 Redis URL 不启用 L2"""
        cm = CacheManager(config={"cache": {"enable_cache": True, "redis_url": ""}})
        assert cm._l2 is None

    def test_redis_url_none(self):
        """None Redis URL 不启用 L2"""
        cm = CacheManager(config={"cache": {"enable_cache": True, "redis_url": None}})
        assert cm._l2 is None


# ══════════════════════════════════════════════════════════════════════════════
# CacheManager cached 装饰器补充测试
# ══════════════════════════════════════════════════════════════════════════════


class TestCachedDecoratorComprehensive:
    """cached 同步缓存装饰器补充测试"""

    def test_cached_with_positional_args(self):
        """位置参数不参与缓存 key（仅 kwargs 参与）"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})

        call_count = 0

        @cm.cached(ttl=300)
        def func(a, b=0):
            nonlocal call_count
            call_count += 1
            return f"{a}-{b}"

        # 使用 kwargs
        r1 = func(1, b=2)
        r2 = func(1, b=2)
        assert r1 == "1-2"
        assert r2 == "1-2"
        assert call_count == 1  # 命中缓存

    def test_cached_different_func_names(self):
        """不同函数名生成不同缓存"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})

        @cm.cached(ttl=300)
        def func_a(key: str = "") -> str:
            return f"a_{key}"

        @cm.cached(ttl=300)
        def func_b(key: str = "") -> str:
            return f"b_{key}"

        r1 = func_a(key="test")
        r2 = func_b(key="test")
        assert r1 == "a_test"
        assert r2 == "b_test"

    def test_cached_complex_kwargs(self):
        """复杂 kwargs 参数"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})

        call_count = 0

        @cm.cached(ttl=300)
        def func(key: str = "", value: int = 0, data: list | None = None) -> dict:
            nonlocal call_count
            call_count += 1
            return {"key": key, "value": value, "data": data}

        r1 = func(key="test", value=42, data=[1, 2, 3])
        r2 = func(key="test", value=42, data=[1, 2, 3])
        assert r1 == r2
        assert call_count == 1

    def test_cached_ttl_expiry(self):
        """缓存 TTL 过期"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})

        call_count = 0

        @cm.cached(ttl=1)
        def func(key: str = "default") -> str:
            nonlocal call_count
            call_count += 1
            return f"result_{key}"

        func(key="test")
        assert call_count == 1

        time.sleep(1.1)
        func(key="test")
        assert call_count == 2  # TTL 过期后重新执行


# ══════════════════════════════════════════════════════════════════════════════
# CacheManager _generate_cache_key 测试
# ══════════════════════════════════════════════════════════════════════════════


class TestGenerateCacheKey:
    """_generate_cache_key 缓存 key 生成测试"""

    def test_key_format(self):
        """key 格式：prefix:func_name:hash"""
        cm = CacheManager(config={"cache": {"enable_cache": True, "key_prefix": "art:"}})
        key = cm._generate_cache_key("my_func", param="value")
        assert key.startswith("art:my_func:")
        # hash 是 8 位 MD5
        hash_part = key.split(":")[-1]
        assert len(hash_part) == 8

    def test_same_kwargs_same_key(self):
        """相同 kwargs 生成相同 key（不论顺序）"""
        cm = CacheManager()
        k1 = cm._generate_cache_key("func", a=1, b=2, c=3)
        k2 = cm._generate_cache_key("func", c=3, b=2, a=1)
        assert k1 == k2

    def test_different_kwargs_different_key(self):
        """不同 kwargs 生成不同 key"""
        cm = CacheManager()
        k1 = cm._generate_cache_key("func", a=1)
        k2 = cm._generate_cache_key("func", a=2)
        assert k1 != k2

    def test_different_func_name_different_key(self):
        """不同函数名生成不同 key"""
        cm = CacheManager()
        k1 = cm._generate_cache_key("func_a", a=1)
        k2 = cm._generate_cache_key("func_b", a=1)
        assert k1 != k2

    def test_empty_kwargs(self):
        """无 kwargs"""
        cm = CacheManager()
        key = cm._generate_cache_key("func")
        assert key.startswith("art:func:")

    def test_complex_value_types(self):
        """复杂值类型"""
        cm = CacheManager()
        k1 = cm._generate_cache_key("func", data=[1, 2, 3], nested={"a": 1})
        k2 = cm._generate_cache_key("func", data=[1, 2, 3], nested={"a": 1})
        assert k1 == k2

    def test_key_is_deterministic(self):
        """key 是确定性的（相同输入相同输出）"""
        cm = CacheManager()
        k1 = cm._generate_cache_key("func", x=1, y="hello")
        k2 = cm._generate_cache_key("func", x=1, y="hello")
        assert k1 == k2
