"""
CircuitBreaker 管理器 — 集中管理外部服务的熔断保护

为关键外部依赖提供熔断保护：
- crawler: 爬虫 HTTP 调用（httpx → 牧集/外部 API）
- data_api: 行情数据源（akshare/xtquant）
- supabase: Supabase 调用
- database: 数据库操作

用法:
    from backend.src.shared.core.circuit_breaker_manager import protect_data_api

    @protect_data_api
    async def fetch_kline(symbol: str):
        ...
"""

import logging
from collections.abc import Callable
from typing import Any, TypeVar

from backend.src.shared.core.circuit_breaker import (
    CircuitBreaker,
    get_circuit_breaker,
    list_circuit_breakers,
    register_circuit_breaker,
)

logger = logging.getLogger(__name__)

F = TypeVar("F", bound=Callable[..., Any])

# ══════════════════════════════════════════════════════════════════════════════
# 预定义熔断器配置
# ══════════════════════════════════════════════════════════════════════════════

# 爬虫：外部 API 调用密集，快速熔断
CB_CRAWLER = CircuitBreaker(
    name="crawler",
    failure_threshold=0.5,
    success_threshold=3,
    recovery_timeout=60.0,
    half_open_max_calls=2,
)

# 行情数据源：偶尔波动，宽松熔断
CB_DATA_API = CircuitBreaker(
    name="data_api",
    failure_threshold=0.6,
    success_threshold=2,
    recovery_timeout=45.0,
    half_open_max_calls=3,
)

# Supabase：核心基础设施，敏感熔断
CB_SUPABASE = CircuitBreaker(
    name="supabase",
    failure_threshold=0.3,
    success_threshold=3,
    recovery_timeout=120.0,
    half_open_max_calls=2,
)

# 数据库：内部操作，宽松熔断
CB_DATABASE = CircuitBreaker(
    name="database",
    failure_threshold=0.5,
    success_threshold=2,
    recovery_timeout=30.0,
    half_open_max_calls=3,
)

# ══════════════════════════════════════════════════════════════════════════════
# 注册到全局表
# ══════════════════════════════════════════════════════════════════════════════

for _cb in [CB_CRAWLER, CB_DATA_API, CB_SUPABASE, CB_DATABASE]:
    register_circuit_breaker(_cb)


# ══════════════════════════════════════════════════════════════════════════════
# 便捷装饰器
# ══════════════════════════════════════════════════════════════════════════════


def protect_crawler(func: F) -> F:
    """爬虫调用熔断保护"""
    return CB_CRAWLER(func)


def protect_data_api(func: F) -> F:
    """行情数据源熔断保护"""
    return CB_DATA_API(func)


def protect_supabase(func: F) -> F:
    """Supabase 调用熔断保护"""
    return CB_SUPABASE(func)


def protect_database(func: F) -> F:
    """数据库操作熔断保护"""
    return CB_DATABASE(func)


# ══════════════════════════════════════════════════════════════════════════════
# 便捷调用方法（带 fallback）
# ══════════════════════════════════════════════════════════════════════════════


async def call_crawler(
    func: Callable[..., Any],
    *args: Any,
    fallback: Callable[..., Any] | None = None,
    **kwargs: Any,
) -> Any:
    """异步爬虫调用（带熔断 + fallback）"""
    return await CB_CRAWLER.acall(func, *args, fallback=fallback, **kwargs)


async def call_data_api(
    func: Callable[..., Any],
    *args: Any,
    fallback: Callable[..., Any] | None = None,
    **kwargs: Any,
) -> Any:
    """异步行情数据源调用（带熔断 + fallback）"""
    return await CB_DATA_API.acall(func, *args, fallback=fallback, **kwargs)


def call_supabase_sync(
    func: Callable[..., Any],
    *args: Any,
    fallback: Callable[..., Any] | None = None,
    **kwargs: Any,
) -> Any:
    """同步 Supabase 调用（带熔断 + fallback）"""
    return CB_SUPABASE.call(func, *args, fallback=fallback, **kwargs)


async def call_supabase_async(
    func: Callable[..., Any],
    *args: Any,
    fallback: Callable[..., Any] | None = None,
    **kwargs: Any,
) -> Any:
    """异步 Supabase 调用（带熔断 + fallback）"""
    return await CB_SUPABASE.acall(func, *args, fallback=fallback, **kwargs)


# ══════════════════════════════════════════════════════════════════════════════
# 管理 API
# ══════════════════════════════════════════════════════════════════════════════


def get_all_breaker_stats() -> dict[str, dict[str, Any]]:
    """获取所有预定义熔断器统计"""
    return list_circuit_breakers()


def reset_breaker(name: str) -> bool:
    """手动重置指定熔断器"""
    cb = get_circuit_breaker(name)
    if cb is None:
        return False
    cb.reset()
    return True


def is_circuit_open(name: str) -> bool:
    """检查熔断器是否打开"""
    cb = get_circuit_breaker(name)
    if cb is None:
        return False
    return cb.is_open
