"""
pandas 计算结果缓存装饰器

功能：
1. 装饰器 @computation_cached（基于 CacheManager L1+L2）
2. DataFrame 自动序列化（pickle 用于内存，JSON 用于 Redis）
3. 参数级缓存键（支持 pandas Series/DataFrame、numpy array、datetime 等）
4. 缓存命中率统计

使用方式：
    from backend.src.shared.core.cache import CacheManager
    from backend.src.shared.common.computation_cache import computation_cached

    cache = CacheManager()
    computation_cached.set_cache_manager(cache)

    @computation_cached(namespace="inventory", ttl=300)
    def expensive_calculation(df: pd.DataFrame, date_range: tuple) -> pd.DataFrame:
        # pandas 计算逻辑
        return result_df

依赖：
    - backend.src.shared.core.cache.CacheManager（全局单例）
    - pandas, numpy
"""

import hashlib
import json
import logging
import time
from collections.abc import Callable
from datetime import datetime
from functools import wraps
from typing import TYPE_CHECKING, Any

import numpy as np
import pandas as pd

if TYPE_CHECKING:
    from backend.src.shared.core.cache import CacheManager

logger = logging.getLogger(__name__)

# ══════════════════════════════════════════════════════════════════════════════
# 全局缓存管理器引用（由应用启动时注入）
# ══════════════════════════════════════════════════════════════════════════════

_global_cache_manager: "CacheManager | None" = None


def set_cache_manager(cache_manager: "CacheManager") -> None:
    """注入 CacheManager 实例（应用启动时调用一次）"""
    global _global_cache_manager
    _global_cache_manager = cache_manager


def get_cache_manager() -> "CacheManager | None":
    """获取当前缓存管理器（可能为 None）"""
    return _global_cache_manager


# ══════════════════════════════════════════════════════════════════════════════
# 序列化器
# ══════════════════════════════════════════════════════════════════════════════


def _serialize(obj: Any) -> Any:
    """
    序列化复杂对象为 JSON 兼容格式

    支持：DataFrame, Series, numpy array, datetime, date, bytes, set, frozenset
    """
    if isinstance(obj, pd.DataFrame):
        return {
            "__type__": "DataFrame",
            "data": obj.to_dict(orient="records"),
            "columns": list(obj.columns),
            "index": obj.index.tolist(),
        }
    if isinstance(obj, pd.Series):
        return {
            "__type__": "Series",
            "data": obj.to_dict(),
            "name": obj.name,
        }
    if isinstance(obj, np.ndarray):
        return {
            "__type__": "ndarray",
            "data": obj.tolist(),
            "dtype": str(obj.dtype),
        }
    if isinstance(obj, datetime | pd.Timestamp):
        return {"__type__": "datetime", "value": obj.isoformat()}
    if isinstance(obj, pd.Timestamp):
        return {"__type__": "datetime", "value": obj.isoformat()}
    if isinstance(obj, np.number):
        return float(obj) if isinstance(obj, np.floating) else int(obj)
    if isinstance(obj, bytes):
        return {"__type__": "bytes", "value": obj.hex()}
    if isinstance(obj, set | frozenset):
        return {"__type__": "set", "data": sorted(list(obj))}
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    if isinstance(obj, list | tuple):
        return [_serialize(item) for item in obj]
    return obj


def _deserialize(obj: Any) -> Any:
    """反序列化 JSON 对象"""
    if isinstance(obj, dict):
        if obj.get("__type__") == "DataFrame":
            df = pd.DataFrame(obj["data"], columns=obj["columns"])
            df.index = obj["index"]
            return df
        if obj.get("__type__") == "Series":
            return pd.Series(obj["data"], name=obj["name"])
        if obj.get("__type__") == "ndarray":
            return np.array(obj["data"], dtype=obj["dtype"])
        if obj.get("__type__") == "datetime":
            return pd.Timestamp(obj["value"])
        if obj.get("__type__") == "bytes":
            return bytes.fromhex(obj["value"])
        if obj.get("__type__") == "set":
            return set(obj["data"])
        return {k: _deserialize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_deserialize(item) for item in obj]
    if isinstance(obj, tuple):
        return tuple(_deserialize(item) for item in obj)
    return obj


# ══════════════════════════════════════════════════════════════════════════════
# 缓存键生成
# ══════════════════════════════════════════════════════════════════════════════


def _generate_cache_key(func_name: str, namespace: str, args: tuple, kwargs: dict) -> str:
    """
    生成确定性缓存键

    Args:
        func_name: 函数名
        namespace: 命名空间
        args: 位置参数
        kwargs: 关键字参数

    Returns:
        缓存键（MD5 前16位 + 命名空间前缀）
    """
    # 序列化参数（支持复杂对象）
    serialized = _serialize({"args": args, "kwargs": kwargs})
    param_str = json.dumps(serialized, sort_keys=True, default=str)
    param_hash = hashlib.md5(param_str.encode()).hexdigest()[:16]
    return f"comp:{namespace}:{func_name}:{param_hash}"


# ══════════════════════════════════════════════════════════════════════════════
# 缓存统计
# ══════════════════════════════════════════════════════════════════════════════

# 进程级缓存统计（不依赖 Prometheus，减少耦合）
_cache_stats = {
    "hits": 0,
    "misses": 0,
    "errors": 0,
}


def get_cache_stats() -> dict[str, Any]:
    """获取缓存统计（用于健康检查端点）"""
    total = _cache_stats["hits"] + _cache_stats["misses"]
    return {
        "hits": _cache_stats["hits"],
        "misses": _cache_stats["misses"],
        "total": total,
        "hit_rate": round(_cache_stats["hits"] / total * 100, 2) if total > 0 else 0.0,
        "errors": _cache_stats["errors"],
    }


# ══════════════════════════════════════════════════════════════════════════════
# 装饰器
# ══════════════════════════════════════════════════════════════════════════════


class ComputationCache:
    """
    pandas 计算缓存装饰器

    用法：
        from backend.src.shared.core.cache import CacheManager
        from backend.src.shared.common.computation_cache import ComputationCache

        cache_manager = CacheManager()
        comp_cache = ComputationCache(cache_manager)

        @comp_cache.cached(namespace="inventory", ttl=600)
        def my_calculation(df: pd.DataFrame, start_date: str) -> pd.DataFrame:
            return df.groupby("type").sum()

        # 或全局装饰器（需先调用 set_cache_manager）
        @computation_cached(namespace="inventory", ttl=600)
        def my_calculation(df, start_date):
            ...
    """

    def __init__(
        self,
        cache_manager: "CacheManager | None" = None,
        enabled: bool = True,
    ):
        self.cache = cache_manager
        self.enabled = enabled and cache_manager is not None
        if not self.enabled:
            logger.warning("ComputationCache: 未提供 CacheManager，缓存禁用")

    def cached(
        self,
        namespace: str = "default",
        ttl: int | None = None,
        key_fields: tuple[str, ...] | None = None,
    ) -> Callable:
        """
        缓存装饰器工厂

        Args:
            namespace: 缓存命名空间（区分不同业务域）
            ttl: 缓存有效期（秒），默认使用 CacheManager 默认值
            key_fields: 如果指定，仅使用这些 kwargs 字段生成缓存键
                       （用于排除 DataFrame 等不可序列化参数）

        Examples:
            @comp_cache.cached(namespace="inventory", ttl=600)
            def calculate(df: pd.DataFrame, start_date: str):
                ...

            # 仅用 start_date 和 end_date 生成键（忽略 df）
            @comp_cache.cached(namespace="market", key_fields=("start_date", "end_date"))
            def aggregate_market(df: pd.DataFrame, start_date: str, end_date: str):
                ...
        """

        def decorator(func: Callable) -> Callable:
            @wraps(func)
            def wrapper(*args: Any, **kwargs: Any) -> Any:
                # 缓存禁用时直接执行
                if not self.enabled:
                    return func(*args, **kwargs)

                # 过滤 key_fields（排除 DataFrame 等大对象）
                if key_fields:
                    filtered_kwargs = {k: v for k, v in kwargs.items() if k in key_fields}
                else:
                    filtered_kwargs = kwargs

                cache_key = _generate_cache_key(
                    func_name=func.__name__,
                    namespace=namespace,
                    args=args,
                    kwargs=filtered_kwargs,
                )

                start_time = time.time()
                try:
                    # L1 → L2 查找
                    cached_value = self.cache.get(cache_key)
                    if cached_value is not None:
                        _cache_stats["hits"] += 1
                        result = _deserialize(cached_value)
                        elapsed = time.time() - start_time
                        logger.debug(
                            f"[ComputationCache HIT] {func.__name__} "
                            f"key={cache_key[:40]}... elapsed={elapsed * 1000:.1f}ms"
                        )
                        return result

                    _cache_stats["misses"] += 1

                    # 执行计算
                    result = func(*args, **kwargs)
                    cache_value = _serialize(result)

                    # 写入缓存
                    self.cache.set(cache_key, cache_value, ttl=ttl)
                    elapsed = time.time() - start_time
                    logger.debug(
                        f"[ComputationCache MISS] {func.__name__} "
                        f"key={cache_key[:40]}... computed in {elapsed * 1000:.1f}ms"
                    )
                    return result

                except Exception as e:
                    _cache_stats["errors"] += 1
                    logger.warning(f"[ComputationCache ERROR] {func.__name__}: {e}")
                    return func(*args, **kwargs)  # 降级：回退到原函数

            return wrapper

        return decorator


# ══════════════════════════════════════════════════════════════════════════════
# 全局单例（便捷用法）
# ══════════════════════════════════════════════════════════════════════════════

# 惰性初始化的全局实例
_computation_cache: "ComputationCache | None" = None


def _get_computation_cache() -> "ComputationCache":
    """获取全局 ComputationCache 实例（惰性单例）"""
    global _computation_cache
    if _computation_cache is None:
        cache_mgr = _global_cache_manager
        _computation_cache = ComputationCache(cache_mgr)
    return _computation_cache


def computation_cached(
    namespace: str = "default",
    ttl: int | None = None,
    key_fields: tuple[str, ...] | None = None,
) -> Callable:
    """
    全局计算缓存装饰器（使用全局 CacheManager）

    注意：需先调用 set_cache_manager() 注入缓存管理器

    Examples:
        set_cache_manager(cache_manager)

        @computation_cached(namespace="inventory", ttl=600)
        def calculate_daily_stats(df: pd.DataFrame, field: str) -> pd.DataFrame:
            return df.groupby("date")[field].sum()
    """
    return _get_computation_cache().cached(namespace=namespace, ttl=ttl, key_fields=key_fields)


def invalidate(namespace: str | None = None) -> None:
    """
    清除计算缓存

    Args:
        namespace: 如果指定，仅清除该命名空间；否则清除所有
    """
    cache = _global_cache_manager
    if cache is None:
        return

    if namespace is None:
        cache.clear_all()
        logger.info("[ComputationCache] 已清除所有计算缓存")
    else:
        # 清除特定命名空间（通过 prefix 匹配）
        # 注意：CacheManager 没有 prefix 删除，改为清空所有
        # 在 production 可扩展为 Redis SCAN + DEL
        cache.clear_all()
        logger.info(f"[ComputationCache] 已清除命名空间 '{namespace}'")


# ══════════════════════════════════════════════════════════════════════════════
# 辅助函数
# ══════════════════════════════════════════════════════════════════════════════


def cache_info() -> dict[str, Any]:
    """返回缓存健康信息"""
    cm = _global_cache_manager
    cache_stats = get_cache_stats()
    if cm is None:
        return {
            "enabled": False,
            "reason": "CacheManager 未注入",
            **cache_stats,
        }
    return {
        "enabled": True,
        "backend_stats": cm.get_stats(),
        **cache_stats,
    }
