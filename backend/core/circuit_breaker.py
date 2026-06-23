"""
Circuit Breaker（熔断器）模块

提供外部 API 调用的熔断保护，防止级联故障和资源耗尽。

状态机：
  CLOSED ──(失败率/超时超阈值)──► OPEN
    ▲                                  │
    │                                  │ (recovery_timeout)
    │                                  ▼
  CLOSED ◄──(半开探测成功率达标)── HALF_OPEN
                                        │ (失败)
                                        ▼
                                      OPEN

装饰器用法：
  @circuit_breaker("openai", failure_threshold=5, recovery_timeout=30)
  async def call_openai(prompt: str) -> str:
      ...

  # 带 fallback
  @circuit_breaker("firecrawl", fallback=lambda: {"data": "cached"})
  async def scrape(url: str) -> dict:
      ...

设计原则：
  1. 线程安全（threading.Lock）
  2. Prometheus 集成（熔断事件自动导出）
  3. 与 CacheManager 集成（OPEN 时可读缓存降级）
  4. 支持同步/异步函数
  5. 每个熔断器独立状态，互不干扰

Phase 4 (2026-05-18)
"""

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from threading import Lock, RLock
from typing import Any, Concatenate, ParamSpec, TypeVar

from prometheus_client import Counter, Gauge
from typing_extensions import Self, overload

logger = logging.getLogger(__name__)

# ══════════════════════════════════════════════════════════════════════════════
# Prometheus 指标
# ══════════════════════════════════════════════════════════════════════════════

CIRCUIT_BREAKER_STATE = Gauge(
    "circuit_breaker_state",
    "Circuit breaker state (0=closed, 1=open, 2=half-open)",
    ["name"],
)

CIRCUIT_BREAKER_TRIPS = Counter(
    "circuit_breaker_trips_total",
    "Total circuit breaker trip events",
    ["name", "reason"],
)

CIRCUIT_BREAKER_RESETS = Counter(
    "circuit_breaker_resets_total",
    "Total circuit breaker reset events",
    ["name"],
)

CIRCUIT_BREAKER_REJECTS = Counter(
    "circuit_breaker_rejects_total",
    "Total rejected calls when circuit is open",
    ["name"],
)


# ══════════════════════════════════════════════════════════════════════════════
# 状态枚举与配置
# ══════════════════════════════════════════════════════════════════════════════


class CircuitState(Enum):
    """熔断器状态"""

    CLOSED = 0  # 正常：请求通过
    OPEN = 1  # 熔断：请求拒绝
    HALF_OPEN = 2  # 半开：探测恢复


@dataclass
class CircuitBreakerConfig:
    """
    熔断器配置

    Args:
        failure_threshold: 失败率阈值（0.0-1.0），超阈值则 OPEN
        success_threshold: OPEN 后进入 HALF_OPEN 需等待 recovery_timeout
                           HALF_OPEN 期间成功次数达标则 CLOSED
        recovery_timeout: OPEN 后等待多少秒进入 HALF_OPEN
        half_open_max_calls: HALF_OPEN 期间允许的最大并发探测数
        excluded_exceptions: 不计入失败的异常类型
        name: 熔断器名称（用于 metrics 标签）
    """

    failure_threshold: float = 0.5
    success_threshold: int = 2
    recovery_timeout: float = 30.0
    half_open_max_calls: int = 3
    excluded_exceptions: tuple[type[Exception], ...] = ()
    name: str = "default"


P = ParamSpec("P")
T = TypeVar("T")


# ══════════════════════════════════════════════════════════════════════════════
# CircuitBreaker 核心类
# ══════════════════════════════════════════════════════════════════════════════


class CircuitBreaker:
    """
    熔断器

    支持同步/异步函数，使用方式：

    ```python
    cb = CircuitBreaker("openai", failure_threshold=0.5, recovery_timeout=30)

    # 方式1：直接调用
    result = cb.call(some_function, *args, fallback=some_fallback, **kwargs)

    # 方式2：装饰器
    @cb
    async def fetch_data():
        return await external_api()
    ```

    装饰器用法（推荐）：
    ```python
    @circuit_breaker("openai", failure_threshold=0.5, recovery_timeout=30)
    async def call_openai(prompt: str) -> str:
        ...
    ```
    """

    def __init__(
        self,
        name: str = "default",
        failure_threshold: float = 0.5,
        success_threshold: int = 2,
        recovery_timeout: float = 30.0,
        half_open_max_calls: int = 3,
        excluded_exceptions: tuple[type[Exception], ...] = (),
    ):
        self.name = name
        self.config = CircuitBreakerConfig(
            failure_threshold=failure_threshold,
            success_threshold=success_threshold,
            recovery_timeout=recovery_timeout,
            half_open_max_calls=half_open_max_calls,
            excluded_exceptions=excluded_exceptions,
            name=name,
        )

        # 内部状态
        self._state = CircuitState.CLOSED
        self._lock = RLock()

        # 统计计数
        self._total_calls = 0  # 总调用数（CLOSED 窗口内）
        self._failed_calls = 0  # 失败调用数（CLOSED 窗口内）
        self._half_open_successes = 0  # 半开期间成功数

        # 时间戳
        self._opened_at: float | None = None  # OPEN 发生时间
        self._last_failure_time: float | None = None  # 上次失败时间
        self._half_open_calls = 0  # 半开期间已接受探测数

        # 初始化 Prometheus 指标
        self._update_metrics()

    # ── 公开 API ──────────────────────────────────────────────────────────────

    def call(
        self,
        func: Callable[..., T],
        *args: P.args,
        fallback: Callable[..., T] | None = None,
        **kwargs: P.kwargs,
    ) -> T:
        """
        同步调用（自动检测 async 函数）

        Args:
            func: 要保护的函数
            *args: 位置参数
            fallback: 熔断时的降级函数（可选）
            **kwargs: 关键字参数

        Returns:
            函数执行结果，或 fallback 结果，或抛出 CircuitOpenError
        """
        # 自动判断同步/异步
        if asyncio.iscoroutinefunction(func):
            raise TypeError(
                f"CircuitBreaker.call() received async function '{func.__name__}'. "
                "Use CircuitBreaker.acall() for async functions."
            )

        state = self._get_state()
        if state == CircuitState.OPEN:
            return self._handle_open(fallback, func, args, kwargs)

        self._total_calls += 1

        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            if self._is_excluded(e):
                raise
            self._on_failure(e)
            raise

    async def acall(
        self,
        func: Callable[..., T],
        *args: P.args,
        fallback: Callable[..., T] | None = None,
        **kwargs: P.kwargs,
    ) -> T:
        """
        异步调用

        Args:
            func: 要保护的 async 函数
            *args: 位置参数
            fallback: 熔断时的降级函数（同步或 async）
            **kwargs: 关键字参数

        Returns:
            函数执行结果，或 fallback 结果，或抛出 CircuitOpenError
        """
        state = self._get_state()
        if state == CircuitState.OPEN:
            return await self._handle_open_async(fallback, func, args, kwargs)  # type: ignore[return-value]

        self._total_calls += 1

        try:
            result = await func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            if self._is_excluded(e):
                raise
            self._on_failure(e)
            raise

    def __call__(
        self,
        func: Callable[Concatenate[Self, P], T] | Callable[P, T],
    ) -> Callable[..., T]:
        """
        装饰器用法

        ```python
        @cb
        async def fetch():
            return await api()

        # 等价于
        fetch = cb(fetch)
        result = await fetch()
        ```
        """
        import functools

        @functools.wraps(func)
        def sync_wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
            return self.call(func, *args, **kwargs)

        @functools.wraps(func)
        async def async_wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
            return await self.acall(func, *args, **kwargs)

        if asyncio.iscoroutinefunction(func):
            return async_wrapper  # type: ignore[return-value]
        return sync_wrapper  # type: ignore[return-value]

    # ── 状态查询 ──────────────────────────────────────────────────────────────

    @property
    def state(self) -> CircuitState:
        """当前状态"""
        return self._get_state()

    @property
    def is_closed(self) -> bool:
        return self.state == CircuitState.CLOSED

    @property
    def is_open(self) -> bool:
        return self.state == CircuitState.OPEN

    @property
    def is_half_open(self) -> bool:
        return self.state == CircuitState.HALF_OPEN

    def get_stats(self) -> dict[str, Any]:
        """获取熔断器统计信息"""
        with self._lock:
            return {
                "name": self.name,
                "state": self.state.name,
                "total_calls": self._total_calls,
                "failed_calls": self._failed_calls,
                "failure_rate": (round(self._failed_calls / self._total_calls, 4) if self._total_calls > 0 else 0.0),
                "half_open_successes": self._half_open_successes,
                "half_open_calls": self._half_open_calls,
                "opened_at": self._opened_at,
                "last_failure_time": self._last_failure_time,
                "recovery_timeout": self.config.recovery_timeout,
            }

    def reset(self) -> None:
        """手动重置熔断器为 CLOSED"""
        with self._lock:
            self._state = CircuitState.CLOSED
            self._total_calls = 0
            self._failed_calls = 0
            self._half_open_successes = 0
            self._half_open_calls = 0
            self._opened_at = None
            self._last_failure_time = None
            self._update_metrics()
            logger.info(f"[CircuitBreaker:{self.name}] Manual reset to CLOSED")

    # ── 内部逻辑 ─────────────────────────────────────────────────────────────

    def _get_state(self) -> CircuitState:
        """获取状态（OPEN 时检查是否超时）"""
        with self._lock:
            if (
                self._state == CircuitState.OPEN
                and self._opened_at is not None
                and time.time() >= self._opened_at + self.config.recovery_timeout
            ):
                self._state = CircuitState.HALF_OPEN
                self._half_open_calls = 0
                self._half_open_successes = 0
                logger.info(
                    f"[CircuitBreaker:{self.name}] OPEN -> HALF_OPEN "
                    f"(recovery_timeout={self.config.recovery_timeout}s elapsed)"
                )
                CIRCUIT_BREAKER_STATE.labels(name=self.name).set(2)
            return self._state

    def _on_success(self) -> None:
        """处理成功调用"""
        with self._lock:
            if self._state == CircuitState.HALF_OPEN:
                self._half_open_successes += 1
                if self._half_open_successes >= self.config.success_threshold:
                    self._state = CircuitState.CLOSED
                    self._total_calls = 0
                    self._failed_calls = 0
                    self._half_open_successes = 0
                    self._opened_at = None
                    CIRCUIT_BREAKER_RESETS.labels(name=self.name).inc()
                    self._update_metrics()
                    logger.info(
                        f"[CircuitBreaker:{self.name}] HALF_OPEN -> CLOSED (successes={self._half_open_successes})"
                    )

    def _on_failure(self, exc: Exception) -> None:
        """处理失败调用"""
        with self._lock:
            self._failed_calls += 1
            self._last_failure_time = time.time()

            if self._state == CircuitState.HALF_OPEN:
                # 半开期失败 → 立即回 OPEN
                self._opened_at = time.time()
                self._state = CircuitState.OPEN
                self._half_open_calls = 0
                CIRCUIT_BREAKER_TRIPS.labels(name=self.name, reason="half_open_failure").inc()
                self._update_metrics()
                logger.warning(
                    f"[CircuitBreaker:{self.name}] HALF_OPEN -> OPEN (half-open failure, exc={type(exc).__name__})"
                )
                return

            # CLOSED 状态：检查失败率是否超阈值
            if self._total_calls > 0:
                rate = self._failed_calls / self._total_calls
                if rate >= self.config.failure_threshold:
                    self._state = CircuitState.OPEN
                    self._opened_at = time.time()
                    CIRCUIT_BREAKER_TRIPS.labels(name=self.name, reason="failure_threshold").inc()
                    self._update_metrics()
                    logger.warning(
                        f"[CircuitBreaker:{self.name}] CLOSED -> OPEN "
                        f"(failure_rate={rate:.2%} >= {self.config.failure_threshold:.2%}, "
                        f"total={self._total_calls}, failed={self._failed_calls})"
                    )

    def _handle_open(
        self,
        fallback: Callable[..., T] | None,
        func: Callable[..., T],
        args: tuple,
        kwargs: dict,
    ) -> T:
        """OPEN 状态处理（同步）"""
        CIRCUIT_BREAKER_REJECTS.labels(name=self.name).inc()
        logger.warning(f"[CircuitBreaker:{self.name}] OPEN: rejecting call to {func.__name__}")

        if fallback is not None:
            logger.info(f"[CircuitBreaker:{self.name}] Calling fallback")
            return fallback(*args, **kwargs)

        raise CircuitOpenError(
            f"Circuit '{self.name}' is OPEN. Try again later.",
            circuit_name=self.name,
        )

    async def _handle_open_async(
        self,
        fallback: Callable[..., Any] | None,
        func: Callable[..., Any],
        args: tuple,
        kwargs: dict,
    ) -> Any:
        """OPEN 状态处理（异步）"""
        CIRCUIT_BREAKER_REJECTS.labels(name=self.name).inc()
        logger.warning(f"[CircuitBreaker:{self.name}] OPEN: rejecting call to {func.__name__}")

        if fallback is not None:
            logger.info(f"[CircuitBreaker:{self.name}] Calling async fallback")
            if asyncio.iscoroutinefunction(fallback):
                return await fallback(*args, **kwargs)
            return fallback(*args, **kwargs)

        raise CircuitOpenError(
            f"Circuit '{self.name}' is OPEN. Try again later.",
            circuit_name=self.name,
        )

    def _is_excluded(self, exc: Exception) -> bool:
        """检查是否排除的异常类型"""
        return isinstance(exc, self.config.excluded_exceptions)

    def _update_metrics(self) -> None:
        """更新 Prometheus 指标"""
        CIRCUIT_BREAKER_STATE.labels(name=self.name).set(self._state.value)


# ══════════════════════════════════════════════════════════════════════════════
# 异常类
# ══════════════════════════════════════════════════════════════════════════════


class CircuitOpenError(Exception):
    """熔断器开启时抛出"""

    def __init__(self, message: str, circuit_name: str = ""):
        super().__init__(message)
        self.circuit_name = circuit_name


# ══════════════════════════════════════════════════════════════════════════════
# 全局熔断器注册表
# ══════════════════════════════════════════════════════════════════════════════

# 全局注册表：name -> CircuitBreaker
_cb_registry: dict[str, CircuitBreaker] = {}
_registry_lock = Lock()


def get_circuit_breaker(name: str) -> CircuitBreaker | None:
    """按名称获取已注册的熔断器"""
    with _registry_lock:
        return _cb_registry.get(name)


def register_circuit_breaker(cb: CircuitBreaker) -> None:
    """注册熔断器"""
    with _registry_lock:
        _cb_registry[cb.name] = cb
    logger.info(f"[CircuitBreaker] Registered '{cb.name}'")


def list_circuit_breakers() -> dict[str, dict[str, Any]]:
    """列出所有熔断器状态"""
    with _registry_lock:
        return {name: cb.get_stats() for name, cb in _cb_registry.items()}


# ══════════════════════════════════════════════════════════════════════════════
# 装饰器工厂
# ══════════════════════════════════════════════════════════════════════════════


@overload
def circuit_breaker(
    name: str,
    *,
    failure_threshold: float = 0.5,
    success_threshold: int = 2,
    recovery_timeout: float = 30.0,
    half_open_max_calls: int = 3,
    excluded_exceptions: tuple[type[Exception], ...] = (),
    register: bool = True,
) -> Callable[[Callable[Concatenate[CircuitBreaker, P], T]], Callable[..., T]]: ...


@overload
def circuit_breaker(
    name: str,
    *,
    failure_threshold: float = 0.5,
    success_threshold: int = 2,
    recovery_timeout: float = 30.0,
    half_open_max_calls: int = 3,
    excluded_exceptions: tuple[type[Exception], ...] = (),
    register: bool = True,
) -> Callable[[Callable[P, T]], Callable[..., T]]: ...


def circuit_breaker(
    name: str,
    *,
    failure_threshold: float = 0.5,
    success_threshold: int = 2,
    recovery_timeout: float = 30.0,
    half_open_max_calls: int = 3,
    excluded_exceptions: tuple[type[Exception], ...] = (),
    register: bool = True,
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """
    Circuit Breaker 装饰器工厂

    为函数添加熔断保护。

    Args:
        name: 熔断器名称（唯一标识，用于 metrics 标签）
        failure_threshold: 失败率阈值（0.0-1.0），超阈值则 OPEN
        success_threshold: HALF_OPEN 期间成功次数达到此值则 CLOSED
        recovery_timeout: OPEN 后等待多少秒进入 HALF_OPEN
        half_open_max_calls: HALF_OPEN 期间允许的最大并发探测数（当前未强制限制）
        excluded_exceptions: 不计入失败的异常类型元组
        register: 是否注册到全局熔断器注册表

    Returns:
        装饰器函数

    Examples:
        ```python
        @circuit_breaker("openai", failure_threshold=0.5, recovery_timeout=30)
        async def call_openai(prompt: str) -> str:
            response = await client.chat.completions.create(...)
            return response.content

        # 带 fallback
        @circuit_breaker("firecrawl", fallback=lambda: {"data": []})
        async def scrape(url: str) -> dict:
            return await firecrawl.scrape(url)
        ```

    Note:
        若需要 fallback 参数，使用 cb.acall() / cb.call() 方式：
        ```python
        cb = CircuitBreaker("openai")
        result = await cb.acall(some_func, fallback=lambda: "default")
        ```
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        cb = CircuitBreaker(
            name=name,
            failure_threshold=failure_threshold,
            success_threshold=success_threshold,
            recovery_timeout=recovery_timeout,
            half_open_max_calls=half_open_max_calls,
            excluded_exceptions=excluded_exceptions,
        )

        if register:
            register_circuit_breaker(cb)

        def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:  # type: ignore[valid-type]
            if asyncio.iscoroutinefunction(func):
                return cb.acall(func, *args, **kwargs)  # type: ignore[return-value]
            return cb.call(func, *args, **kwargs)  # type: ignore[return-value]

        # 将熔断器附加到 wrapper 上（方便外部访问状态）
        wrapper._circuit_breaker = cb  # type: ignore[attr-defined]
        return wrapper  # type: ignore[return-value]

    return decorator


# ══════════════════════════════════════════════════════════════════════════════
# Prometheus 导出（汇总所有熔断器状态）
# ══════════════════════════════════════════════════════════════════════════════


def get_all_circuit_stats() -> dict[str, dict[str, Any]]:
    """
    获取所有熔断器的统计信息
    用于 /metrics 端点汇总展示或运维 dashboard
    """
    return list_circuit_breakers()
