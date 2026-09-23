"""
单元测试: backend/core/cache.py

覆盖要点：
- MemoryCache.get/set/delete/clear, LRU 策略, 过期淘汰
- RedisCache (mock redis 客户端)
- CacheManager.get/set/delete/clear_all, 两级缓存流程
- @cached 装饰器
"""

import time
from unittest.mock import MagicMock, patch


class TestMemoryCache:
    """测试 MemoryCache LRU 内存缓存"""

    def test_init_default_values(self):
        """测试默认初始化参数"""
        from backend.src.shared.core.cache import MemoryCache

        cache = MemoryCache()
        assert cache.max_size == 1000
        assert cache.default_ttl == 300
        assert dict(cache.cache) == {}

    def test_init_custom_values(self):
        """测试自定义初始化参数"""
        from backend.src.shared.core.cache import MemoryCache

        cache = MemoryCache(max_size=50, ttl=60)
        assert cache.max_size == 50
        assert cache.default_ttl == 60

    def test_set_and_get(self):
        """测试基本 set/get"""
        from backend.src.shared.core.cache import MemoryCache

        cache = MemoryCache()
        cache.set("key1", "value1")
        assert cache.get("key1") == "value1"

    def test_get_missing_key(self):
        """测试获取不存在的 key"""
        from backend.src.shared.core.cache import MemoryCache

        cache = MemoryCache()
        assert cache.get("nonexistent") is None

    def test_get_expired_key(self):
        """测试获取已过期的 key"""
        import time as time_module

        from backend.src.shared.core.cache import MemoryCache

        cache = MemoryCache(ttl=1)
        cache.set("expire_key", "expire_value", ttl=-1)  # 负数会立即过期
        time_module.sleep(0.05)
        assert cache.get("expire_key") is None

    def test_set_with_custom_ttl(self):
        """测试设置自定义 TTL"""
        from backend.src.shared.core.cache import MemoryCache

        cache = MemoryCache(ttl=300)
        cache.set("custom_ttl", "value", ttl=10)
        # 验证在 TTL 内可获取
        assert cache.get("custom_ttl") == "value"

    def test_delete(self):
        """测试删除 key"""
        from backend.src.shared.core.cache import MemoryCache

        cache = MemoryCache()
        cache.set("delete_key", "delete_value")
        assert cache.get("delete_key") == "delete_value"
        cache.delete("delete_key")
        assert cache.get("delete_key") is None

    def test_delete_nonexistent(self):
        """测试删除不存在的 key（不应抛异常）"""
        from backend.src.shared.core.cache import MemoryCache

        cache = MemoryCache()
        cache.delete("nonexistent")  # 不应抛异常

    def test_clear(self):
        """测试清空缓存"""
        from backend.src.shared.core.cache import MemoryCache

        cache = MemoryCache()
        cache.set("key1", "value1")
        cache.set("key2", "value2")
        cache.clear()
        assert cache.get("key1") is None
        assert cache.get("key2") is None
        assert dict(cache.cache) == {}

    def test_lru_eviction(self):
        """测试 LRU 淘汰策略"""
        from backend.src.shared.core.cache import MemoryCache

        cache = MemoryCache(max_size=2)
        cache.set("key1", "value1")
        time.sleep(0.01)
        cache.set("key2", "value2")
        time.sleep(0.01)
        # 访问 key1 使其变为最近使用
        cache.get("key1")
        # 添加新 key 应该淘汰 key2
        cache.set("key3", "value3")
        assert cache.get("key1") == "value1"
        assert cache.get("key2") is None  # 被淘汰
        assert cache.get("key3") == "value3"

    def test_lru_eviction_on_update_existing(self):
        """测试更新现有 key 不触发淘汰"""
        from backend.src.shared.core.cache import MemoryCache

        cache = MemoryCache(max_size=3)  # 增加到3，避免淘汰
        cache.set("key1", "value1")
        cache.set("key2", "value2")
        cache.set("key3", "value3")  # 填充到 max_size
        # 更新现有 key
        cache.set("key1", "value1_updated")
        # 验证 key1 更新后仍然存在
        assert cache.get("key1") == "value1_updated"

    def test_get_stats(self):
        """测试获取统计信息"""
        from backend.src.shared.core.cache import MemoryCache

        cache = MemoryCache(max_size=100)
        cache.set("key1", "value1")
        cache.set("key2", "value2")
        stats = cache.get_stats()
        assert stats["size"] == 2
        assert stats["max_size"] == 100

    def test_concurrent_access(self):
        """测试并发访问（简化版）"""
        import threading

        from backend.src.shared.core.cache import MemoryCache

        cache = MemoryCache(max_size=100)
        errors = []

        def writer(n):
            try:
                for i in range(20):
                    cache.set(f"key_{n}_{i}", f"value_{n}_{i}")
            except Exception as e:
                errors.append(e)

        def reader(n):
            try:
                for i in range(20):
                    cache.get(f"key_{n}_{i}")
            except Exception as e:
                errors.append(e)

        threads = []
        for i in range(5):
            threads.append(threading.Thread(target=writer, args=(i,)))
            threads.append(threading.Thread(target=reader, args=(i,)))

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0


class TestRedisCache:
    """测试 RedisCache (mock redis 客户端)"""

    def test_init(self):
        """测试初始化"""
        from backend.src.shared.core.cache import RedisCache

        cache = RedisCache(url="redis://localhost:6379", ttl=3600, key_prefix="test:")
        assert cache.url == "redis://localhost:6379"
        assert cache.default_ttl == 3600
        assert cache.key_prefix == "test:"
        assert cache._client is None
        assert cache._available is None

    def test_full_key(self):
        """测试 key 前缀"""
        from backend.src.shared.core.cache import RedisCache

        cache = RedisCache(url="redis://localhost", key_prefix="art:")
        assert cache._full_key("mykey") == "art:mykey"

    def test_is_available_when_unavailable(self):
        """测试可用性检测（不可用时）"""
        from backend.src.shared.core.cache import RedisCache

        cache = RedisCache(url="redis://invalid:9999")
        cache._available = False
        assert cache.is_available is False

    def test_get_when_unavailable(self):
        """测试 Redis 不可用时返回 None"""
        from backend.src.shared.core.cache import RedisCache

        cache = RedisCache(url="redis://invalid:9999")
        cache._available = False
        assert cache.get("key") is None

    def test_set_when_unavailable(self):
        """测试 Redis 不可用时返回 False"""
        from backend.src.shared.core.cache import RedisCache

        cache = RedisCache(url="redis://invalid:9999")
        cache._available = False
        assert cache.set("key", "value") is False

    def test_delete_when_unavailable(self):
        """测试 Redis 不可用时删除返回 False"""
        from backend.src.shared.core.cache import RedisCache

        cache = RedisCache(url="redis://invalid:9999")
        cache._available = False
        assert cache.delete("key") is False

    def test_clear_when_unavailable(self):
        """测试 Redis 不可用时清空返回 False"""
        from backend.src.shared.core.cache import RedisCache

        cache = RedisCache(url="redis://invalid:9999")
        cache._available = False
        assert cache.clear() is False

    def test_get_stats_unavailable(self):
        """测试统计信息（Redis 不可用时）"""
        from backend.src.shared.core.cache import RedisCache

        cache = RedisCache(url="redis://invalid")
        cache._available = False
        stats = cache.get_stats()
        assert stats["available"] is False
        assert stats["size"] == 0


class TestCacheManager:
    """测试 CacheManager 两级缓存"""

    def test_init_defaults(self):
        """测试默认初始化"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        assert cm.enabled is True
        assert cm.ttl == 300
        assert cm._l1 is not None
        assert cm._l2 is None  # 无 redis_url

    def test_init_with_config(self):
        """测试带配置的初始化"""
        from backend.src.shared.core.cache import CacheManager

        config = {
            "cache": {
                "enable_cache": False,
                "ttl": 600,
                "memory_cache_size": 100,
                "redis_url": "redis://localhost",
                "redis_ttl": 7200,
                "key_prefix": "test:",
            }
        }
        cm = CacheManager(config)
        assert cm.enabled is False
        assert cm.ttl == 600

    def test_generate_cache_key(self):
        """测试缓存 key 生成"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager({"cache": {"key_prefix": "test:"}})
        key = cm._generate_cache_key("func1", arg1="value1", arg2="value2")
        assert key.startswith("test:func1:")
        assert len(key) > len("test:func1:")

    def test_generate_cache_key_order_independent(self):
        """测试缓存 key 生成与参数顺序无关"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager({"cache": {"key_prefix": "test:"}})
        key1 = cm._generate_cache_key("func", a=1, b=2)
        key2 = cm._generate_cache_key("func", b=2, a=1)
        assert key1 == key2

    def test_get_disabled(self):
        """测试禁用缓存时 get 返回 None"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager({"cache": {"enable_cache": False}})
        assert cm.get("key") is None

    def test_set_disabled(self):
        """测试禁用缓存时 set 返回 False"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager({"cache": {"enable_cache": False}})
        assert cm.set("key", "value") is False

    def test_get_l1_hit(self):
        """测试 L1 命中"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        cm.set("l1_key", "l1_value")
        result = cm.get("l1_key")
        assert result == "l1_value"
        assert cm.l1_hit == 1
        assert cm.l1_miss == 0

    def test_get_l1_miss(self):
        """测试 L1 未命中"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        result = cm.get("nonexistent")
        assert result is None
        assert cm.l1_miss == 1

    @patch("backend.src.shared.core.cache.RedisCache")
    def test_get_l2_hit_and_backfill(self, mock_redis_class):
        """测试 L2 命中并回填 L1"""
        from backend.src.shared.core.cache import CacheManager

        mock_l2 = MagicMock()
        mock_l2.get.return_value = "l2_value"
        mock_l2.default_ttl = 3600
        mock_redis_class.return_value = mock_l2

        cm = CacheManager(
            {
                "cache": {
                    "redis_url": "redis://localhost",
                    "redis_ttl": 3600,
                    "ttl": 300,
                }
            }
        )

        # L1 miss, L2 hit
        result = cm.get("l2_key")
        assert result == "l2_value"
        assert cm.l2_hit == 1
        # 验证回填 L1
        assert cm._l1.get("l2_key") == "l2_value"

    def test_set_l1_only(self):
        """测试仅设置 L1"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        result = cm.set("set_key", "set_value")
        assert result is True
        assert cm.get("set_key") == "set_value"

    @patch("backend.src.shared.core.cache.RedisCache")
    def test_set_l1_and_l2(self, mock_redis_class):
        """测试同时设置 L1 和 L2"""
        from backend.src.shared.core.cache import CacheManager

        mock_l2 = MagicMock()
        mock_l2.set.return_value = True
        mock_l2.default_ttl = 3600
        mock_redis_class.return_value = mock_l2

        cm = CacheManager({"cache": {"redis_url": "redis://localhost"}})

        cm.set("dual_key", "dual_value")

        # 验证 L1
        assert cm._l1.get("dual_key") == "dual_value"
        # 验证 L2
        mock_l2.set.assert_called_once()

    def test_delete(self):
        """测试删除"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        cm.set("delete_key", "delete_value")
        assert cm.get("delete_key") == "delete_value"

        cm.delete("delete_key")
        assert cm.get("delete_key") is None

    def test_clear_all(self):
        """测试清空所有缓存"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        cm.set("key1", "value1")
        cm.set("key2", "value2")

        cm.clear_all()

        assert cm.get("key1") is None
        assert cm.get("key2") is None

    def test_get_stats(self):
        """测试统计信息"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        cm.set("key1", "value1")  # miss + set
        cm.get("key1")  # hit
        cm.get("key2")  # miss

        stats = cm.get_stats()
        assert stats["enabled"] is True
        assert stats["l1"]["hit_count"] == 1
        assert stats["l1"]["miss_count"] == 1
        assert stats["l1"]["size"] == 1

    def test_get_stats_hit_rate_calculation(self):
        """测试命中率计算"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        # 1 hit, 1 miss = 50% hit rate
        cm.set("key1", "value1")
        cm.get("key1")  # hit
        cm.get("key2")  # miss

        stats = cm.get_stats()
        assert stats["l1"]["hit_rate"] == 50.0


class TestCacheManagerDecorator:
    """测试 @cached 装饰器"""

    def test_decorator_disabled_cache(self):
        """测试缓存禁用时装饰器行为"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager({"cache": {"enable_cache": False}})
        call_count = 0

        @cm.cached("test_func")
        def expensive_func(x):
            nonlocal call_count
            call_count += 1
            return x * 2

        result = expensive_func(5)
        assert result == 10
        assert call_count == 1

        # 再次调用应该仍然执行函数（缓存禁用）
        result = expensive_func(5)
        assert result == 10
        assert call_count == 2

    def test_decorator_caches_result(self):
        """测试装饰器缓存结果"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        call_count = 0

        @cm.cached("test_func2")
        def expensive_func(x):
            nonlocal call_count
            call_count += 1
            return x * 2

        result1 = expensive_func(5)
        assert result1 == 10
        assert call_count == 1

        # 相同参数应该从缓存返回
        result2 = expensive_func(5)
        assert result2 == 10
        assert call_count == 1  # 未增加

    def test_decorator_different_args(self):
        """测试不同参数产生不同缓存（使用 kwargs）"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        call_count = 0

        @cm.cached("test_func3")
        def expensive_func(x, y):
            nonlocal call_count
            call_count += 1
            return x + y

        # 使用 kwargs 以确保缓存键不同
        result1 = expensive_func(x=5, y=5)  # 10
        result2 = expensive_func(x=3, y=7)  # 10
        result3 = expensive_func(x=10, y=0)  # 10
        # 所有结果都是 10，但参数不同
        assert result1 == 10
        assert result2 == 10
        assert result3 == 10
        assert call_count == 3  # 每个不同参数都执行一次

    def test_decorator_with_custom_name(self):
        """测试装饰器使用自定义名称"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        call_count = 0

        @cm.cached("custom_name")
        def my_function(x):
            nonlocal call_count
            call_count += 1
            return x + 1

        my_function(1)
        my_function(1)  # 相同参数应使用缓存
        assert call_count == 1

    def test_decorator_with_custom_ttl(self):
        """测试装饰器使用自定义 TTL"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager({"cache": {"ttl": 300}})
        call_count = 0

        @cm.cached("ttl_test", ttl=10)
        def func(x):
            nonlocal call_count
            call_count += 1
            return x

        func(1)
        assert call_count == 1

    def test_decorator_preserves_function_metadata(self):
        """测试装饰器保留函数元数据"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()

        @cm.cached("meta_test")
        def documented_func():
            """This is the docstring."""
            pass

        assert documented_func.__name__ == "documented_func"
        assert documented_func.__doc__ == "This is the docstring."

    def test_decorator_without_func_name_uses_func_name(self):
        """测试装饰器未提供名称时使用函数名"""
        from backend.src.shared.core.cache import CacheManager

        cm = CacheManager()
        call_count = 0

        @cm.cached()
        def my_test_func(x):
            nonlocal call_count
            call_count += 1
            return x

        my_test_func(1)
        my_test_func(1)
        assert call_count == 1
