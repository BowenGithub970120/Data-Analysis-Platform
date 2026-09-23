"""
Tests for backend/core/cache.py
"""

import time

from backend.src.shared.core.cache import CacheManager, MemoryCache


class TestMemoryCache:
    """MemoryCache 行为测试"""

    def test_set_and_get(self):
        """基本 set/get"""
        cache = MemoryCache(max_size=10, ttl=60)
        cache.set("key1", "value1")
        assert cache.get("key1") == "value1"

    def test_get_nonexistent(self):
        """不存在的 key 返回 None"""
        cache = MemoryCache()
        assert cache.get("nonexistent") is None

    def test_ttl_expiry(self):
        """TTL 过期后返回 None"""
        cache = MemoryCache(ttl=1)
        cache.set("key", "value")
        assert cache.get("key") == "value"
        time.sleep(1.1)
        assert cache.get("key") is None

    def test_delete(self):
        """删除 key"""
        cache = MemoryCache()
        cache.set("key", "value")
        cache.delete("key")
        assert cache.get("key") is None

    def test_clear(self):
        """清空所有缓存"""
        cache = MemoryCache()
        cache.set("k1", "v1")
        cache.set("k2", "v2")
        cache.clear()
        assert cache.get("k1") is None
        assert cache.get("k2") is None

    def test_lru_eviction(self):
        """LRU 驱逐：当缓存满时驱逐最久未访问的 key"""
        cache = MemoryCache(max_size=2, ttl=60)
        cache.set("a", 1)
        cache.set("b", 2)
        time.sleep(0.01)
        # 访问 a（使其不是 LRU）
        cache.get("a")
        time.sleep(0.01)
        # 添加 c 会驱逐 b（b 是 LRU）
        cache.set("c", 3)
        assert cache.get("a") == 1
        assert cache.get("b") is None
        assert cache.get("c") == 3

    def test_stats(self):
        """统计信息"""
        cache = MemoryCache()
        cache.set("k", "v")
        stats = cache.get_stats()
        assert stats["size"] == 1
        assert stats["max_size"] == cache.max_size


class TestCacheManager:
    """CacheManager 行为测试"""

    def test_disabled_returns_none(self):
        """enabled=False 时 get 返回 None"""
        cm = CacheManager(config={"cache": {"enable_cache": False}})
        cm.set("key", "value")
        assert cm.get("key") is None

    def test_enabled_basic(self):
        """enabled=True 时正常缓存（L1）"""
        cm = CacheManager(config={"cache": {"enable_cache": True, "ttl": 60}})
        cm.set("key", "value")
        assert cm.get("key") == "value"
        assert cm.l1_hit == 1
        assert cm.l1_miss == 0

    def test_hit_miss_count(self):
        """命中/未命中计数"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})
        cm.set("key", "value")
        cm.get("key")  # hit
        cm.get("key")  # hit
        cm.get("missing")  # miss
        assert cm.l1_hit == 2
        assert cm.l1_miss == 1

    def test_generate_cache_key(self):
        """缓存 key 生成（MD5 hash）"""
        cm = CacheManager()
        key1 = cm._generate_cache_key("func", arg1="value1")
        key2 = cm._generate_cache_key("func", arg1="value2")
        assert key1 != key2
        assert key1.startswith("art:func:")

    def test_key_prefix(self):
        """自定义 key prefix"""
        cm = CacheManager(config={"cache": {"key_prefix": "test:"}})
        key = cm._generate_cache_key("f", a=1)
        assert key.startswith("test:f:")

    def test_delete(self):
        """删除缓存"""
        cm = CacheManager()
        cm.set("key", "value")
        cm.delete("key")
        assert cm.get("key") is None

    def test_two_tier_flow_l1_hit(self):
        """两级缓存：L1 命中时不查询 L2"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})
        cm.set("key", "value")
        cm.get("key")
        assert cm.l1_hit == 1
        assert cm.l2_miss == 0  # L2 未被查询

    def test_two_tier_l2_fill_back(self):
        """两级缓存：L1 未命中时查询 L2 并回填 L1（无 Redis 时行为正确）"""
        cm = CacheManager(config={"cache": {"enable_cache": True, "redis_url": ""}})
        # 直接操作 L2 为 None，模拟无 Redis 环境
        cm._l2 = None
        # L1 miss → L2 is None → returns None
        result = cm.get("no_such_key")
        assert result is None
        assert cm.l1_miss == 1
        assert cm.l2_miss == 0  # L2 is None，不计数

    def test_stats_structure(self):
        """统计结构包含 L1 + L2"""
        cm = CacheManager(config={"cache": {"enable_cache": True}})
        cm.set("k", "v")
        cm.get("k")
        stats = cm.get_stats()
        assert "l1" in stats
        assert "l2" in stats
        assert stats["l1"]["hit_count"] == 1
        assert stats["l2"]["available"] is False


class TestRedisCache:
    """RedisCache 降级行为测试（无 Redis 时）"""

    def test_graceful_degradation_no_url(self):
        """无 redis_url 时 is_available 返回 False"""
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="", ttl=300)
        assert rc.is_available is False
        assert rc.get("any_key") is None
        assert rc.set("key", "value") is False

    def test_graceful_degradation_invalid_url(self):
        """无效 redis_url 时降级不抛异常"""
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="redis://invalid-host:9999", ttl=300)
        # 惰性检测，首次 get 不抛异常
        assert rc.get("key") is None
        assert rc.is_available is False

    def test_get_stats_when_unavailable(self):
        """Redis 不可用时 get_stats 返回 available=False"""
        from backend.src.shared.core.cache import RedisCache

        rc = RedisCache(url="", ttl=300)
        stats = rc.get_stats()
        assert stats["available"] is False
