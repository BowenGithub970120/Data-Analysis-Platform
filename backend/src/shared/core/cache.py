"""
多级缓存管理器：内存 L1 + Redis/Valkey L2
功能：
1. L1: LRU 内存缓存（OrderedDict, O(1) 淘汰/访问）
2. L2: Redis/Valkey 分布式缓存（SCAN 非阻塞迭代，进程间共享）
3. 缓存装饰器 @cached / @async_cached
4. 缓存统计（含 hit/miss/rate + Redis 可用状态）

优化记录：
- MemoryCache: 使用 OrderedDict 实现 O(1) LRU（原 O(n) min() 遍历）
- RedisCache: 所有 KEYS 命令 → SCAN 游标迭代（原 O(N) 阻塞）
- CacheManager: 统计计数器加锁保护（原多线程 += 非原子）
- CacheManager: L1 默认容量 200 → 1000
- CacheManager: 新增 @async_cached 装饰器（支持 FastAPI async 路由）

配置项（settings 或 config dict）：
  enable_cache: bool       是否启用缓存（默认 True）
  ttl: int                 默认 TTL 秒数（默认 300）
  memory_cache_size: int    L1 最大条目数（默认 1000）
  redis_url: str            Redis/Valkey 连接 URL（默认 "" 表示不启用）
  redis_ttl: int            Redis TTL 秒数（默认 3600）
  key_prefix: str           key 前缀（默认 "art:"）
"""

import hashlib
import json
import logging
import time
from collections import OrderedDict
from collections.abc import Callable
from functools import wraps
from threading import Lock
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import redis

from backend.src.shared.core.metrics import CACHE_HITS, CACHE_MISSES

logger = logging.getLogger(__name__)

# ══════════════════════════════════════════════════════════════════════════════
# TTL 分级配置
# ══════════════════════════════════════════════════════════════════════════════

CACHE_TTL_PROFILES: dict[str, int] = {
    "hot": 30,  # 热点数据：30 秒
    "warm": 300,  # 温热数据：5 分钟
    "cool": 1800,  # 冷却数据：30 分钟
    "cold": 7200,  # 冷数据：2 小时
    "frozen": 86400,  # 冻结数据：24 小时
}


# ━━━ L1: 内存缓存（OrderedDict O(1) LRU）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class MemoryCache:
    """LRU 内存缓存（OrderedDict 实现，O(1) get/set/evict）"""

    def __init__(self, max_size: int = 1000, ttl: int = 300):
        self.max_size = max_size
        self.default_ttl = ttl
        self.cache: OrderedDict[str, tuple[Any, float]] = OrderedDict()  # key -> (value, expire_time)
        self.lock = Lock()

    def get(self, key: str) -> Any | None:
        with self.lock:
            if key not in self.cache:
                return None
            value, expire_time = self.cache[key]
            if time.time() > expire_time:
                self.cache.pop(key, None)
                return None
            # O(1) 标记为最近访问（移到末尾）
            self.cache.move_to_end(key)
            return value

    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        with self.lock:
            # key 已存在：先删除（后续重新放入末尾）
            if key in self.cache:
                del self.cache[key]
            # 缓存满时 O(1) 淘汰最久未访问的（OrderedDict 第一个元素）
            elif len(self.cache) >= self.max_size:
                self.cache.popitem(last=False)
            expire_time = time.time() + (ttl or self.default_ttl)
            self.cache[key] = (value, expire_time)

    def delete(self, key: str) -> None:
        with self.lock:
            self.cache.pop(key, None)

    def clear(self) -> None:
        with self.lock:
            self.cache.clear()

    def keys(self) -> list[str]:
        """返回所有有效 key（不含已过期的）"""
        with self.lock:
            now = time.time()
            return [k for k, (_, exp) in self.cache.items() if now <= exp]

    def get_stats(self) -> dict[str, Any]:
        with self.lock:
            return {
                "size": len(self.cache),
                "max_size": self.max_size,
            }


# ━━━ L2: Redis 缓存（SCAN 非阻塞）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class RedisCache:
    """
    Redis/Valkey 缓存客户端（SCAN 非阻塞，惰性初始化，失败时优雅降级）。
    """

    def __init__(self, url: str, ttl: int = 3600, key_prefix: str = "art:"):
        self.url = url
        self.default_ttl = ttl
        self.key_prefix = key_prefix
        self._client: "redis.Redis | None" = None  # noqa: UP037
        self._available: bool | None = None  # None=未检测, True=可用, False=不可用
        self._lock = Lock()

    def _ensure_client(self) -> "redis.Redis | None":
        """惰性初始化客户端，失败时标记为不可用"""
        if self._available is False:
            return None
        if self._client is not None:
            return self._client
        with self._lock:
            if self._client is not None or self._available is False:
                return self._client
            try:
                import redis as _redis

                self._client = _redis.from_url(
                    self.url,
                    socket_connect_timeout=3,
                    socket_timeout=3,
                    decode_responses=True,
                )
                self._client.ping()
                self._available = True
                logger.info(f"[RedisCache] 连接成功: {self.url}")
            except Exception as e:
                self._available = False
                self._client = None
                logger.warning(f"[RedisCache] Redis 不可用，降级为纯内存缓存: {e}")
        return self._client

    @property
    def is_available(self) -> bool:
        return self._ensure_client() is not None

    def _full_key(self, key: str) -> str:
        return f"{self.key_prefix}{key}"

    def get(self, key: str) -> Any | None:
        client = self._ensure_client()
        if client is None:
            return None
        try:
            raw = client.get(self._full_key(key))
            if raw is None:
                return None
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError, Exception):
            return None

    def set(self, key: str, value: Any, ttl: int | None = None) -> bool:
        client = self._ensure_client()
        if client is None:
            return False
        try:
            expire = ttl or self.default_ttl
            serialized = json.dumps(value, default=str)
            client.setex(self._full_key(key), expire, serialized)
            return True
        except Exception as _exc:
            logger.exception("Suppressed error in cache")
            return False

    def delete(self, key: str) -> bool:
        client = self._ensure_client()
        if client is None:
            return False
        try:
            client.delete(self._full_key(key))
            return True
        except Exception as _exc:
            logger.exception("Suppressed error in cache")
            return False

    def clear(self) -> bool:
        """清空当前 prefix 下所有 key（SCAN + DELETE，非阻塞）"""
        client = self._ensure_client()
        if client is None:
            return False
        try:
            pattern = f"{self.key_prefix}*"
            cursor = 0
            while True:
                cursor, keys = client.scan(cursor, match=pattern, count=100)
                if keys:
                    client.delete(*keys)
                if cursor == 0:
                    break
            return True
        except Exception as _exc:
            logger.exception("Suppressed error in cache")
            return False

    def get_many(self, keys: list[str]) -> dict[str, Any | None]:
        client = self._ensure_client()
        if client is None:
            return {k: None for k in keys}
        try:
            full_keys = [self._full_key(k) for k in keys]
            pipe = client.pipeline()
            for fk in full_keys:
                pipe.get(fk)
            raw_vals = pipe.execute()
            result: dict[str, Any | None] = {}
            for k, raw in zip(keys, raw_vals, strict=False):
                if raw is not None:
                    result[k] = json.loads(raw)
                else:
                    result[k] = None
            return result
        except Exception as _exc:
            logger.exception("Suppressed error in cache")
            return {k: None for k in keys}

    def set_many(self, mapping: dict[str, Any], ttl: int | None = None) -> bool:
        client = self._ensure_client()
        if client is None:
            return False
        try:
            expire = ttl or self.default_ttl
            pipe = client.pipeline()
            for key, value in mapping.items():
                serialized = json.dumps(value, default=str)
                pipe.setex(self._full_key(key), expire, serialized)
            pipe.execute()
            return True
        except Exception as _exc:
            logger.exception("Suppressed error in cache")
            return False

    def clear_namespace(self, namespace: str) -> int:
        """清空命名空间下所有 key（SCAN + DELETE，非阻塞）"""
        client = self._ensure_client()
        if client is None:
            return 0
        try:
            pattern = f"{self.key_prefix}{namespace}:*"
            deleted = 0
            cursor = 0
            while True:
                cursor, keys = client.scan(cursor, match=pattern, count=100)
                if keys:
                    client.delete(*keys)
                    deleted += len(keys)
                if cursor == 0:
                    break
            return deleted
        except Exception as _exc:
            logger.exception("Suppressed error in cache")
            return 0

    def get_namespace_keys(self, namespace: str) -> list[str]:
        """获取命名空间下所有 key（SCAN 非阻塞迭代）"""
        client = self._ensure_client()
        if client is None:
            return []
        try:
            pattern = f"{self.key_prefix}{namespace}:*" if namespace else f"{self.key_prefix}*"
            all_keys: list[str] = []
            cursor = 0
            while True:
                cursor, keys = client.scan(cursor, match=pattern, count=100)
                all_keys.extend(keys)
                if cursor == 0:
                    break
            return all_keys
        except Exception as _exc:
            logger.exception("Suppressed error in cache")
            return []

    def get_stats(self) -> dict[str, Any]:
        """Redis 统计信息（SCAN 非阻塞计数）"""
        client = self._ensure_client()
        if client is None:
            return {"available": False, "size": 0}
        try:
            info = client.info("memory")
            pattern = f"{self.key_prefix}*"
            count = 0
            cursor = 0
            while True:
                cursor, keys = client.scan(cursor, match=pattern, count=100)
                count += len(keys)
                if cursor == 0:
                    break
            return {
                "available": True,
                "size": count,
                "used_memory_human": info.get("used_memory_human", "N/A"),
            }
        except Exception as _exc:
            logger.exception("Suppressed error in cache")
            return {"available": False, "size": 0}


# ━━━ 两级缓存管理器 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class CacheManager:
    """
    两级缓存管理器（L1 内存 + L2 Redis）。

    读取流程（read-through）：
      1. 查 L1 内存 → 命中则返回
      2. L1 未命中 → 查 L2 Redis → 命中则回填 L1 并返回
      3. 两者都未命中 → 返回 None

    写入流程（write-through）：同时写入 L1 和 L2（L2 失败不影响 L1）
    """

    def __init__(self, config: dict[str, Any] | None = None):
        cache_cfg = (config or {}).get("cache", {})
        self.enabled = cache_cfg.get("enable_cache", True)
        self.ttl = cache_cfg.get("ttl", 300)

        # ── L1: 内存缓存（默认容量从 200 提升至 1000）─────────────────────
        self._l1 = MemoryCache(
            max_size=cache_cfg.get("memory_cache_size", 1000),
            ttl=self.ttl,
        )

        # ── L2: Redis 缓存（可选）───────────────────────────────────────────
        redis_url = cache_cfg.get("redis_url") or ""
        self._l2: RedisCache | None = None
        if redis_url:
            self._l2 = RedisCache(
                url=redis_url,
                ttl=cache_cfg.get("redis_ttl", 3600),
                key_prefix=cache_cfg.get("key_prefix", "art:"),
            )
            self._key_prefix = cache_cfg.get("key_prefix", "art:")
        else:
            self._key_prefix = cache_cfg.get("key_prefix", "art:")

        # ── 统计（加锁保护，多线程安全）───────────────────────────────────
        self._stats_lock = Lock()
        self.l1_hit = 0
        self.l1_miss = 0
        self.l2_hit = 0
        self.l2_miss = 0
        self._l2_fresh_fills = 0

        logger.info(
            f"CacheManager 初始化: enabled={self.enabled}, ttl={self.ttl}s, redis={'启用' if self._l2 else '禁用'}"
        )

    def _generate_cache_key(self, func_name: str, *args: Any, **kwargs: Any) -> str:
        # 提取用户身份：如果调用方通过 kwargs/args 传入了 user（Depends(get_current_user)），
        # 必须纳入 key，否则不同用户会共享同一缓存（quant-shared TTL 缓存越权读取）。
        user_id = self._extract_user_id(args, kwargs)
        if user_id is not None:
            kwargs = {**kwargs, "_user_id": user_id}
        sorted_params = sorted(kwargs.items())
        param_str = json.dumps(sorted_params, sort_keys=True, default=str)
        param_hash = hashlib.md5(param_str.encode()).hexdigest()[:8]
        return f"{self._key_prefix}{func_name}:{param_hash}"

    @staticmethod
    def _extract_user_id(args: tuple[Any, ...], kwargs: dict[str, Any]) -> str | None:
        """从 Depends 注入的 user dict 中提取用户 id，用于缓存 key 隔离。"""
        candidates: list[Any] = []
        for key in ("_user", "current_user", "user", "_current_user"):
            if key in kwargs:
                candidates.append(kwargs[key])
        candidates.extend(a for a in args if isinstance(a, dict))
        for cand in candidates:
            if not isinstance(cand, dict):
                continue
            for field in ("sub", "user_id", "id"):
                val = cand.get(field)
                if val:
                    return str(val)
        return None

    # ── 核心 API ─────────────────────────────────────────────────────────────

    def get(self, key: str) -> Any | None:
        if not self.enabled:
            return None

        l1_val = self._l1.get(key)
        if l1_val is not None:
            with self._stats_lock:
                self.l1_hit += 1
            try:
                CACHE_HITS.labels(cache_type="memory").inc()
            except Exception:
                pass
            return l1_val
        with self._stats_lock:
            self.l1_miss += 1
        try:
            CACHE_MISSES.labels(cache_type="memory").inc()
        except Exception:
            pass

        if self._l2 is not None:
            l2_val = self._l2.get(key)
            if l2_val is not None:
                with self._stats_lock:
                    self.l2_hit += 1
                    self._l2_fresh_fills += 1
                self._l1.set(key, l2_val, ttl=min(self.ttl, self._l2.default_ttl))
                return l2_val
            with self._stats_lock:
                self.l2_miss += 1

        return None

    def set(self, key: str, value: Any, ttl: int | None = None) -> bool:
        if not self.enabled:
            return False

        effective_ttl = ttl or self.ttl
        self._l1.set(key, value, ttl=effective_ttl)

        if self._l2 is not None:
            l2_ttl = ttl or self._l2.default_ttl
            self._l2.set(key, value, ttl=l2_ttl)

        return True

    def delete(self, key: str) -> bool:
        self._l1.delete(key)
        if self._l2 is not None:
            self._l2.delete(key)
        return True

    def clear_all(self) -> bool:
        self._l1.clear()
        if self._l2 is not None:
            self._l2.clear()
        return True

    # ── 批量操作 ─────────────────────────────────────────────────────────────

    def get_many(self, keys: list[str]) -> dict[str, Any | None]:
        if not self.enabled:
            return {k: None for k in keys}

        result: dict[str, Any | None] = {}
        l2_keys: list[str] = []

        for key in keys:
            val = self._l1.get(key)
            if val is not None:
                with self._stats_lock:
                    self.l1_hit += 1
                result[key] = val
            else:
                with self._stats_lock:
                    self.l1_miss += 1
                result[key] = None
                l2_keys.append(key)

        if l2_keys and self._l2 is not None and self._l2.is_available:
            l2_vals = self._l2.get_many(l2_keys)
            for key in l2_keys:
                l2_val = l2_vals.get(key)
                if l2_val is not None:
                    with self._stats_lock:
                        self.l2_hit += 1
                        self._l2_fresh_fills += 1
                    result[key] = l2_val
                    self._l1.set(key, l2_val, ttl=min(self.ttl, self._l2.default_ttl))
                else:
                    with self._stats_lock:
                        self.l2_miss += 1

        return result

    def set_many(self, mapping: dict[str, Any], ttl: int | None = None) -> bool:
        if not self.enabled:
            return False

        effective_ttl = ttl or self.ttl
        for key, value in mapping.items():
            self._l1.set(key, value, ttl=effective_ttl)

        if self._l2 is not None and self._l2.is_available:
            l2_ttl = ttl or self._l2.default_ttl
            self._l2.set_many(mapping, ttl=l2_ttl)

        return True

    def keys(self) -> list[str]:
        l1_keys = self._l1.keys() if self.enabled else []
        l2_keys: list[str] = []
        if self._l2 is not None and self._l2.is_available:
            l2_keys = self._l2.get_namespace_keys("")
            l2_keys = [k.removeprefix(self._key_prefix) for k in l2_keys]
        return list({*l1_keys, *l2_keys})

    # ── 命名空间管理 ─────────────────────────────────────────────────────────

    def clear_namespace(self, namespace: str) -> int:
        cleared = 0
        if self._l2 is not None and self._l2.is_available:
            cleared = self._l2.clear_namespace(namespace)
        return cleared

    def get_namespace_keys(self, namespace: str) -> list[str]:
        if self._l2 is not None and self._l2.is_available:
            return self._l2.get_namespace_keys(namespace)
        return []

    # ── 统计 ─────────────────────────────────────────────────────────────────

    def get_stats(self) -> dict[str, Any]:
        try:
            pass
        except Exception:
            pass
        with self._stats_lock:
            total = self.l1_hit + self.l1_miss
            hit_rate = (self.l1_hit / total * 100) if total > 0 else 0.0
            l1_hit_c = self.l1_hit
            l1_miss_c = self.l1_miss
            l2_hit_c = self.l2_hit
            l2_miss_c = self.l2_miss
            l2_fresh_c = self._l2_fresh_fills
        redis_stats = self._l2.get_stats() if self._l2 else {"available": False, "size": 0}
        return {
            "enabled": self.enabled,
            "l1": {
                **self._l1.get_stats(),
                "hit_count": l1_hit_c,
                "miss_count": l1_miss_c,
                "hit_rate": round(hit_rate, 2),
            },
            "l2": {
                **redis_stats,
                "hit_count": l2_hit_c,
                "miss_count": l2_miss_c,
                "fresh_fills": l2_fresh_c,
            },
        }

    # ── 装饰器 ───────────────────────────────────────────────────────────────

    def cached(self, func_name: str | None = None, ttl: int | None = None):
        """同步缓存装饰器"""

        def decorator(func: Callable) -> Callable:
            @wraps(func)
            def wrapper(*args: Any, **kwargs: Any) -> Any:
                if not self.enabled:
                    return func(*args, **kwargs)
                name = func_name or func.__name__
                cache_key = self._generate_cache_key(name, *args, **kwargs)
                cached_value = self.get(cache_key)
                if cached_value is not None:
                    return cached_value
                result = func(*args, **kwargs)
                self.set(cache_key, result, ttl=ttl)
                return result

            return wrapper

        return decorator

    def async_cached(self, func_name: str | None = None, ttl: int | None = None):
        """异步缓存装饰器（用于 FastAPI async def 路由）"""

        def decorator(func: Callable) -> Callable:
            @wraps(func)
            async def wrapper(*args: Any, **kwargs: Any) -> Any:
                if not self.enabled:
                    return await func(*args, **kwargs)
                name = func_name or func.__name__
                cache_key = self._generate_cache_key(name, *args, **kwargs)
                cached_value = self.get(cache_key)
                if cached_value is not None:
                    return cached_value
                result = await func(*args, **kwargs)
                self.set(cache_key, result, ttl=ttl)
                return result

            return wrapper

        return decorator
