"""
ComputationCache 测试
验证装饰器、序列化、缓存统计等功能
"""

import pandas as pd

from backend.src.shared.common.computation_cache import (
    _deserialize,
    _generate_cache_key,
    _serialize,
    cache_info,
    get_cache_stats,
    invalidate,
    set_cache_manager,
)


class TestSerializer:
    """序列化/反序列化测试"""

    def test_serialize_dataframe(self) -> None:
        """验证 DataFrame 序列化"""
        df = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})
        serialized = _serialize(df)

        assert serialized["__type__"] == "DataFrame"
        assert len(serialized["data"]) == 3
        assert serialized["columns"] == ["a", "b"]

    def test_roundtrip_dataframe(self) -> None:
        """验证 DataFrame 往返序列化"""
        df = pd.DataFrame({"a": [1.0, 2.0], "b": [3.0, 4.0]})
        serialized = _serialize(df)
        restored = _deserialize(serialized)

        assert isinstance(restored, pd.DataFrame)
        assert list(restored.columns) == ["a", "b"]
        assert restored["a"].tolist() == [1.0, 2.0]

    def test_roundtrip_series(self) -> None:
        """验证 Series 往返序列化"""
        s = pd.Series([1, 2, 3], name="values")
        restored = _deserialize(_serialize(s))

        assert isinstance(restored, pd.Series)
        assert restored.name == "values"
        assert restored.tolist() == [1, 2, 3]

    def test_roundtrip_datetime(self) -> None:
        """验证 datetime 往返序列化"""
        import datetime

        dt = datetime.datetime(2026, 5, 18, 10, 30, 0)
        restored = _deserialize(_serialize(dt))

        assert isinstance(restored, pd.Timestamp)
        assert str(restored) == "2026-05-18 10:30:00"

    def test_serialize_mixed_args(self) -> None:
        """验证混合参数序列化"""
        args = (
            pd.DataFrame({"x": [1, 2]}),
            {"start": "2026-01-01", "end": "2026-05-18"},
        )
        serialized = _serialize(args)
        assert len(serialized) == 2


class TestCacheKey:
    """缓存键生成测试"""

    def test_same_args_same_key(self) -> None:
        """相同参数生成相同键"""
        key1 = _generate_cache_key("func", "ns", (1, 2), {"a": 3})
        key2 = _generate_cache_key("func", "ns", (1, 2), {"a": 3})
        assert key1 == key2

    def test_different_args_different_key(self) -> None:
        """不同参数生成不同键"""
        key1 = _generate_cache_key("func", "ns", (1,), {})
        key2 = _generate_cache_key("func", "ns", (2,), {})
        assert key1 != key2

    def test_namespace_prefix(self) -> None:
        """命名空间影响键前缀"""
        key = _generate_cache_key("func", "inventory", (), {})
        assert key.startswith("comp:inventory:func:")


class TestComputationCache:
    """装饰器测试"""

    def test_cache_hit_returns_cached_value(self) -> None:
        """验证缓存命中时直接返回缓存值（不重新计算）"""
        from backend.src.shared.common.computation_cache import ComputationCache
        from backend.src.shared.core.cache import CacheManager

        # 创建独立缓存
        cache = CacheManager({"cache": {"enable_cache": True, "ttl": 60}})
        comp_cache = ComputationCache(cache)

        compute_count = 0

        @comp_cache.cached(namespace="test", ttl=60)
        def expensive_func(df: pd.DataFrame, param: int) -> pd.DataFrame:
            nonlocal compute_count
            compute_count += 1
            return df * param

        df = pd.DataFrame({"a": [1, 2, 3]})

        # 第一次调用：执行计算
        result1 = expensive_func(df, 10)
        assert compute_count == 1

        # 第二次调用（相同参数）：命中缓存
        result2 = expensive_func(df, 10)
        assert compute_count == 1  # 未重新计算
        assert result1.equals(result2)

    def test_cache_miss_executes_func(self) -> None:
        """验证缓存未命中时执行函数"""
        from backend.src.shared.common.computation_cache import ComputationCache
        from backend.src.shared.core.cache import CacheManager

        cache = CacheManager({"cache": {"enable_cache": True}})
        comp_cache = ComputationCache(cache)

        call_count = 0

        @comp_cache.cached(namespace="test")
        def func(param: int) -> int:
            nonlocal call_count
            call_count += 1
            return param * 2

        func(1)
        func(2)  # 不同参数，缓存未命中
        func(1)  # 同参数，命中

        assert call_count == 2  # 只执行了 2 次

    def test_invalidates_clears_cache(self) -> None:
        """验证 invalidate 清除缓存"""
        from backend.src.shared.common.computation_cache import (
            ComputationCache,
            set_cache_manager,
        )
        from backend.src.shared.core.cache import CacheManager

        cache = CacheManager({"cache": {"enable_cache": True}})
        set_cache_manager(cache)
        comp_cache = ComputationCache(cache)

        call_count = 0

        @comp_cache.cached(namespace="inv_test2")
        def func(x: int) -> int:
            nonlocal call_count
            call_count += 1
            return x * 2

        func(5)
        assert call_count == 1

        # 清除该命名空间缓存
        invalidate(namespace="inv_test2")

        func(5)
        assert call_count == 2  # 重新计算了

    def test_cache_disabled_returns_raw_result(self) -> None:
        """验证缓存禁用时直接返回原函数结果"""
        from backend.src.shared.common.computation_cache import ComputationCache

        comp_cache = ComputationCache(enabled=False)

        @comp_cache.cached(namespace="test")
        def func(x: int) -> int:
            return x * 3

        result = func(4)
        assert result == 12

    def test_key_fields_filters_kwargs(self) -> None:
        """验证 key_fields 过滤 kwargs（args 不受影响）"""
        from backend.src.shared.common.computation_cache import ComputationCache
        from backend.src.shared.core.cache import CacheManager

        cache = CacheManager({"cache": {"enable_cache": True}})
        comp_cache = ComputationCache(cache)

        call_count = 0

        @comp_cache.cached(namespace="kf_test2", key_fields=("start",))
        def aggregate(
            start: str,
            end: str,
            data: list | None = None,
        ) -> dict:
            nonlocal call_count
            call_count += 1
            return {"start": start, "end": end, "len": len(data) if data else 0}

        # 第一次调用
        aggregate(start="2026-01-01", end="2026-05-18", data=[1, 2, 3])
        assert call_count == 1

        # 相同 start，不同 end/data → 命中缓存（忽略 end 和 data）
        result2 = aggregate(start="2026-01-01", end="2099-12-31", data=[4, 5, 6, 7, 8])
        assert call_count == 1
        assert result2["len"] == 3  # 返回的是缓存的 data=[1,2,3] 结果


class TestGlobalSingleton:
    """全局单例测试"""

    def test_set_cache_manager_and_use(self) -> None:
        """验证全局缓存管理器注入"""
        from backend.src.shared.core.cache import CacheManager

        cache = CacheManager({"cache": {"enable_cache": True}})
        set_cache_manager(cache)

        # 验证注入成功
        stats = cache_info()
        assert stats["enabled"] is True

    def test_get_cache_stats(self) -> None:
        """验证统计信息"""
        stats = get_cache_stats()
        assert "hits" in stats
        assert "misses" in stats
        assert "hit_rate" in stats


class TestIntegration:
    """集成测试：模拟真实计算场景"""

    def test_pandas_groupby_calculation(self) -> None:
        """模拟库存计算：groupby + sum"""
        from backend.src.shared.common.computation_cache import ComputationCache
        from backend.src.shared.core.cache import CacheManager

        cache = CacheManager({"cache": {"enable_cache": True}})
        comp_cache = ComputationCache(cache)

        @comp_cache.cached(namespace="inventory")
        def calculate_daily_stats(df: pd.DataFrame, field: str) -> pd.DataFrame:
            return df.groupby("date")[field].sum().reset_index()

        # 模拟数据
        df = pd.DataFrame(
            {
                "date": ["2026-01-01", "2026-01-01", "2026-01-02"],
                "type": ["inbound", "outbound", "inbound"],
                "amount": [100.0, 50.0, 80.0],
            }
        )

        # 第一次计算
        result1 = calculate_daily_stats(df, "amount")
        assert len(result1) == 2  # 2 天

        # 第二次相同参数：命中缓存
        result2 = calculate_daily_stats(df, "amount")
        assert result1.equals(result2)
