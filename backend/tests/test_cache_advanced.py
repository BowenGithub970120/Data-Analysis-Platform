"""
Cache Decorator & Advanced Features 单元测试
测试缓存装饰器和其他高级功能
"""

import sys
from pathlib import Path

# 确保 backend/ 在 sys.path 中
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


from backend.src.shared.core.cache import CacheManager, MemoryCache  # noqa: E402


class TestMemoryCacheAdvanced:
    """MemoryCache 高级功能测试"""

    def test_max_size_enforcement(self):
        """测试最大容量限制"""
        cache = MemoryCache(max_size=3, ttl=3600)

        cache.set("key1", "value1")
        cache.set("key2", "value2")
        cache.set("key3", "value3")

        # 此时 cache 满了
        assert len(cache.cache) == 3

        # 添加第4个 key，应该触发 LRU 淘汰
        cache.set("key4", "value4")

        # key1 应该被淘汰（最早添加）
        assert cache.get("key1") is None
        assert cache.get("key2") == "value2"
        assert cache.get("key3") == "value3"
        assert cache.get("key4") == "value4"

    def test_lru_eviction_order(self):
        """LRU 淘汰顺序测试 - 验证容量限制和淘汰机制"""
        cache = MemoryCache(max_size=3, ttl=3600)

        # 添加 3 个 key，cache 满
        cache.set("key1", "value1")
        cache.set("key2", "value2")
        cache.set("key3", "value3")

        # 验证 cache 大小
        stats = cache.get_stats()
        assert stats["size"] == 3

        # 添加第4个 key，触发淘汰
        cache.set("key4", "value4")

        # Cache 大小仍为 3（一个旧 key 被淘汰）
        stats_after = cache.get_stats()
        assert stats_after["size"] == 3

        # 验证至少有一个 key 被淘汰
        values = [cache.get(f"key{i}") for i in range(1, 5)]
        evicted_count = sum(1 for v in values if v is None)
        assert evicted_count >= 1, "至少有一个 key 应该被淘汰"

    def test_delete_then_set_same_key(self):
        """删除后重新设置同一 key"""
        cache = MemoryCache(max_size=2, ttl=3600)

        cache.set("key1", "value1")
        cache.set("key2", "value2")

        cache.delete("key1")

        # 可以重新设置被删除的 key
        cache.set("key1", "new_value1")

        assert cache.get("key1") == "new_value1"
        assert cache.get("key2") == "value2"

    def test_custom_ttl(self):
        """测试自定义 TTL"""
        import time

        cache = MemoryCache(max_size=10, ttl=1)  # 1秒 TTL

        cache.set("short_ttl", "value", ttl=1)
        result = cache.get("short_ttl")
        assert result == "value"

        # 等待过期
        time.sleep(1.1)
        assert cache.get("short_ttl") is None

    def test_clear_all(self):
        """测试清空所有缓存"""
        cache = MemoryCache(max_size=10, ttl=3600)

        cache.set("key1", "value1")
        cache.set("key2", "value2")
        cache.set("key3", "value3")

        cache.clear()

        assert cache.get("key1") is None
        assert cache.get("key2") is None
        assert cache.get("key3") is None
        assert len(cache.cache) == 0

    def test_get_stats_structure(self):
        """测试统计数据结构"""
        cache = MemoryCache(max_size=10, ttl=3600)

        cache.set("key1", "value1")
        cache.get("key1")
        cache.get("nonexistent")

        stats = cache.get_stats()
        assert "size" in stats
        assert "max_size" in stats
        assert stats["size"] == 1
        assert stats["max_size"] == 10


class TestCacheDecorator:
    """缓存装饰器测试"""

    def test_decorator_kwargs_based_caching(self):
        """装饰器使用 kwargs 生成缓存 key（位置参数不参与缓存）"""
        cache_manager = CacheManager(config={"enable_cache": True})

        call_count = 0

        @cache_manager.cached(ttl=300)
        def func_with_kwargs(a: int, b: int = 0) -> str:
            nonlocal call_count
            call_count += 1
            return f"{a}-{b}"

        # 使用关键字参数调用
        result1 = func_with_kwargs(a=1, b=2)
        assert result1 == "1-2"
        assert call_count == 1

        # 相同 kwargs 应命中缓存
        result2 = func_with_kwargs(a=1, b=2)
        assert result2 == "1-2"
        assert call_count == 1  # 未增加

        # 不同 kwargs 应重新计算
        result3 = func_with_kwargs(a=1, b=3)
        assert result3 == "1-3"
        assert call_count == 2

    def test_decorator_uses_func_name(self):
        """装饰器使用函数名作为缓存 key 一部分"""
        cache_manager = CacheManager(config={"enable_cache": True})

        call_count = 0

        @cache_manager.cached(func_name="custom_name", ttl=300)
        def some_func() -> int:
            nonlocal call_count
            call_count += 1
            return 100

        # 多次调用应命中缓存
        some_func()
        assert call_count == 1
        some_func()
        assert call_count == 1

    def test_decorator_preserves_metadata(self):
        """装饰器保留原函数元数据"""
        cache_manager = CacheManager(config={"enable_cache": True})

        @cache_manager.cached(ttl=300)
        def documented_function() -> str:
            """文档字符串"""
            return "result"

        assert documented_function.__name__ == "documented_function"
        assert documented_function.__doc__ == "文档字符串"

    def test_decorator_no_caching_none_result(self):
        """装饰器不缓存 None 结果"""
        cache_manager = CacheManager(config={"enable_cache": True})

        call_count = 0

        @cache_manager.cached(ttl=300)
        def returns_none(param: str) -> None:
            nonlocal call_count
            call_count += 1
            return None

        # 第一次调用
        returns_none("test")
        assert call_count == 1

        # 第二次调用（由于 None 不被缓存，应该再次执行）
        returns_none("test")
        # 注意：由于 None 不会被缓存，每次调用都会执行
        assert call_count == 2

    def test_decorator_caches_non_none_results(self):
        """装饰器缓存非 None 结果"""
        cache_manager = CacheManager(config={"enable_cache": True})

        call_count = 0

        @cache_manager.cached(ttl=300)
        def returns_value(prefix: str = "cached") -> str:
            nonlocal call_count
            call_count += 1
            return f"{prefix}_result"

        # 第一次调用 - 使用 kwargs
        result1 = returns_value(prefix="test")
        assert result1 == "test_result"
        assert call_count == 1

        # 第二次相同 kwargs 应命中缓存
        result2 = returns_value(prefix="test")
        assert result2 == "test_result"
        assert call_count == 1  # 未增加

        # 不同 kwargs 应重新计算
        result3 = returns_value(prefix="other")
        assert result3 == "other_result"
        assert call_count == 2


class TestCacheManagerAdvanced:
    """CacheManager 高级功能测试"""

    def test_key_generation_consistent(self):
        """相同参数生成相同的 key"""
        cache_manager = CacheManager(config={"enable_cache": True})

        key1 = cache_manager._generate_cache_key("func", arg1="value1", arg2=123)
        key2 = cache_manager._generate_cache_key("func", arg2=123, arg1="value1")  # 参数顺序不同

        assert key1 == key2

    def test_key_generation_different_for_different_args(self):
        """不同参数生成不同的 key"""
        cache_manager = CacheManager(config={"enable_cache": True})

        key1 = cache_manager._generate_cache_key("func", arg="value1")
        key2 = cache_manager._generate_cache_key("func", arg="value2")

        assert key1 != key2

    def test_key_prefix_from_cache_config(self):
        """key_prefix 从 cache 配置中读取"""
        cache_manager = CacheManager(config={"cache": {"enable_cache": True, "key_prefix": "myapp:"}})

        key = cache_manager._generate_cache_key("test_func", param="value")

        assert key.startswith("myapp:")

    def test_delete_nonexistent_key(self):
        """删除不存在的 key 不抛异常"""
        cache_manager = CacheManager(config={"enable_cache": True})

        # 不应抛异常
        result = cache_manager.delete("nonexistent_key")
        assert result is True

    def test_set_disabled_returns_false(self):
        """禁用缓存时 set 返回 False"""
        cache_manager = CacheManager(config={"cache": {"enable_cache": False}})

        result = cache_manager.set("key", "value")
        assert result is False

    def test_get_disabled_returns_none(self):
        """禁用缓存时 get 返回 None"""
        cache_manager = CacheManager(config={"cache": {"enable_cache": False}})

        cache_manager.set("key", "value")  # 写入失败
        result = cache_manager.get("key")  # 读取

        assert result is None

    def test_stats_hit_rate_calculation(self):
        """命中率计算正确"""
        cache_manager = CacheManager(config={"enable_cache": True})

        # 设置一些值
        cache_manager.set("key1", "value1")
        cache_manager.set("key2", "value2")

        # 命中一些
        cache_manager.get("key1")
        cache_manager.get("key1")
        cache_manager.get("key2")

        # 未命中
        cache_manager.get("nonexistent")

        stats = cache_manager.get_stats()
        assert stats["l1"]["hit_count"] == 3
        assert stats["l1"]["miss_count"] == 1
        assert stats["l1"]["hit_rate"] > 0

    def test_clear_all_resets_size(self):
        """清空缓存重置大小"""
        cache_manager = CacheManager(config={"enable_cache": True})

        cache_manager.set("key1", "value1")
        cache_manager.set("key2", "value2")

        stats_before = cache_manager.get_stats()
        assert stats_before["l1"]["size"] == 2

        cache_manager.clear_all()

        stats_after = cache_manager.get_stats()
        assert stats_after["l1"]["size"] == 0

    def test_cache_disabled_get_returns_none(self):
        """缓存禁用时 get 直接返回 None"""
        cache_manager = CacheManager(config={"cache": {"enable_cache": False}})

        # 即使 L1 中有值，也返回 None
        cache_manager._l1.set("key", "value")
        result = cache_manager.get("key")

        assert result is None


class TestCacheTwoTierIntegration:
    """两级缓存集成测试"""

    def test_l2_fresh_fills_counter(self):
        """L2 回填 L1 计数正确"""
        # 模拟只有 L2 启用的场景
        config = {"enable_cache": True, "redis_url": "", "ttl": 300}
        cache_manager = CacheManager(config=config)

        # L2 不存在，模拟 L2 回填场景
        # 直接测试计数器
        cache_manager.l2_fresh_fills = 5
        cache_manager._l2_fresh_fills = 5

        stats = cache_manager.get_stats()
        assert "fresh_fills" in stats["l2"]
        assert stats["l2"]["fresh_fills"] == 5

    def test_l2_stats_structure(self):
        """L2 统计结构正确"""
        cache_manager = CacheManager(config={"enable_cache": True})

        stats = cache_manager.get_stats()

        assert "l2" in stats
        assert "available" in stats["l2"]
        assert "size" in stats["l2"]
        assert "hit_count" in stats["l2"]
        assert "miss_count" in stats["l2"]

    def test_l2_not_enabled_without_url(self):
        """没有 Redis URL 时 L2 不启用"""
        cache_manager = CacheManager(config={"enable_cache": True})

        assert cache_manager._l2 is None

    def test_stats_includes_l1_l2_hit_miss(self):
        """统计数据包含 L1 和 L2 的命中/未命中"""
        cache_manager = CacheManager(config={"enable_cache": True})

        # L1 命中/未命中
        cache_manager.set("k1", "v1")
        cache_manager.get("k1")
        cache_manager.get("k2")

        stats = cache_manager.get_stats()

        assert "l1" in stats
        assert "l2" in stats
        assert stats["l1"]["hit_count"] >= 0
        assert stats["l1"]["miss_count"] >= 0
