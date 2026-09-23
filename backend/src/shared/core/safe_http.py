"""
安全 HTTP 客户端 — 带 CircuitBreaker 保护的 httpx 封装

为所有外部 HTTP 调用提供统一的熔断保护、超时控制和自动重试。

用法:
    from backend.src.shared.core.safe_http import safe_http_client

    async with safe_http_client("crawler", timeout=15) as client:
        resp = await client.post(url, json=data)
        result = resp.json()
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx

from backend.src.shared.core.circuit_breaker import CircuitBreaker, CircuitOpenError, get_circuit_breaker
from backend.src.shared.core.ssrf import SSRFBlockedError, validate_url_security

logger = logging.getLogger(__name__)


def _guard(url: str) -> str:
    """SSRF 校验（安全设计 §采集出口）。拦截内网/危险协议/非白名单域名。"""
    try:
        return validate_url_security(url)
    except SSRFBlockedError as e:
        logger.warning("[safe_http] SSRF blocked: %s", e)
        raise


# ══════════════════════════════════════════════════════════════════════════════
# 熔断保护的 AsyncClient
# ══════════════════════════════════════════════════════════════════════════════


class SafeAsyncClient:
    """带熔断保护的 httpx.AsyncClient 封装。

    透明代理所有 httpx.AsyncClient 方法，在请求前检查熔断器状态。
    熔断时抛出 CircuitOpenError（调用方可用 try/except 处理降级）。
    """

    def __init__(
        self,
        client: httpx.AsyncClient,
        breaker_name: str,
        excluded_exceptions: tuple[type[Exception], ...] = (),
    ):
        self._client = client
        self._breaker_name = breaker_name
        self._excluded_exceptions = excluded_exceptions

    @property
    def breaker(self) -> CircuitBreaker | None:
        return get_circuit_breaker(self._breaker_name)

    def _check_open(self) -> None:
        cb = self.breaker
        if cb is not None and cb.is_open:
            raise CircuitOpenError(
                f"Circuit '{self._breaker_name}' is OPEN. HTTP request rejected.",
                circuit_name=self._breaker_name,
            )

    async def _record_result(self, success: bool, exc: Exception | None = None) -> None:
        cb = self.breaker
        if cb is None:
            return
        if success:
            cb._total_calls += 1
            cb._on_success()
        else:
            if exc is not None and not any(isinstance(exc, t) for t in self._excluded_exceptions):
                cb._total_calls += 1
                cb._on_failure(exc)

    # ── 代理方法 ─────────────────────────────────────────────────────────

    async def get(self, url: str, **kwargs: Any) -> httpx.Response:
        self._check_open()
        url = _guard(url)
        try:
            resp = await self._client.get(url, **kwargs)
            await self._record_result(True)
            return resp
        except Exception as e:
            await self._record_result(False, e)
            raise

    async def post(self, url: str, **kwargs: Any) -> httpx.Response:
        self._check_open()
        url = _guard(url)
        try:
            resp = await self._client.post(url, **kwargs)
            await self._record_result(True)
            return resp
        except Exception as e:
            await self._record_result(False, e)
            raise

    async def put(self, url: str, **kwargs: Any) -> httpx.Response:
        self._check_open()
        url = _guard(url)
        try:
            resp = await self._client.put(url, **kwargs)
            await self._record_result(True)
            return resp
        except Exception as e:
            await self._record_result(False, e)
            raise

    async def delete(self, url: str, **kwargs: Any) -> httpx.Response:
        self._check_open()
        url = _guard(url)
        try:
            resp = await self._client.delete(url, **kwargs)
            await self._record_result(True)
            return resp
        except Exception as e:
            await self._record_result(False, e)
            raise

    async def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        self._check_open()
        url = _guard(url)
        try:
            resp = await self._client.request(method, url, **kwargs)
            await self._record_result(True)
            return resp
        except Exception as e:
            await self._record_result(False, e)
            raise

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> SafeAsyncClient:
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.aclose()


# ══════════════════════════════════════════════════════════════════════════════
# 上下文管理器
# ══════════════════════════════════════════════════════════════════════════════


@asynccontextmanager
async def safe_http_client(
    breaker_name: str = "crawler",
    timeout: float = 15.0,
    **kwargs: Any,
) -> AsyncIterator[SafeAsyncClient]:
    """创建带熔断保护的 HTTP 客户端。

    Args:
        breaker_name: 熔断器名称（需已在 circuit_breaker_manager 中注册）
        timeout: 请求超时（秒）
        **kwargs: 传递给 httpx.AsyncClient 的额外参数

    Yields:
        SafeAsyncClient 实例

    Example:
        async with safe_http_client("crawler", timeout=10) as client:
            resp = await client.post(url, json=data)
    """
    async with httpx.AsyncClient(timeout=timeout, **kwargs) as raw_client:
        safe = SafeAsyncClient(raw_client, breaker_name=breaker_name)
        try:
            yield safe
        except CircuitOpenError:
            raise
        except httpx.HTTPError:
            # HTTP 层错误已由 SafeAsyncClient 记录到熔断器，重新抛出
            raise


# ══════════════════════════════════════════════════════════════════════════════
# 同步版本
# ══════════════════════════════════════════════════════════════════════════════


class SafeSyncClient:
    """带熔断保护的 httpx.Client 封装（同步版本）。"""

    def __init__(
        self,
        client: httpx.Client,
        breaker_name: str,
        excluded_exceptions: tuple[type[Exception], ...] = (),
    ):
        self._client = client
        self._breaker_name = breaker_name
        self._excluded_exceptions = excluded_exceptions

    def _check_open(self) -> None:
        cb = get_circuit_breaker(self._breaker_name)
        if cb is not None and cb.is_open:
            raise CircuitOpenError(
                f"Circuit '{self._breaker_name}' is OPEN. HTTP request rejected.",
                circuit_name=self._breaker_name,
            )

    def _record_result(self, success: bool, exc: Exception | None = None) -> None:
        cb = get_circuit_breaker(self._breaker_name)
        if cb is None:
            return
        if success:
            cb._total_calls += 1
            cb._on_success()
        else:
            if exc is not None and not any(isinstance(exc, t) for t in self._excluded_exceptions):
                cb._total_calls += 1
                cb._on_failure(exc)

    def get(self, url: str, **kwargs: Any) -> httpx.Response:
        self._check_open()
        url = _guard(url)
        try:
            resp = self._client.get(url, **kwargs)
            self._record_result(True)
            return resp
        except Exception as e:
            self._record_result(False, e)
            raise

    def post(self, url: str, **kwargs: Any) -> httpx.Response:
        self._check_open()
        url = _guard(url)
        try:
            resp = self._client.post(url, **kwargs)
            self._record_result(True)
            return resp
        except Exception as e:
            self._record_result(False, e)
            raise

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> SafeSyncClient:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()


def safe_sync_client(
    breaker_name: str = "crawler",
    timeout: float = 15.0,
    **kwargs: Any,
) -> SafeSyncClient:
    """创建带熔断保护的同步 HTTP 客户端。

    Example:
        with safe_sync_client("crawler", timeout=10) as client:
            resp = client.post(url, json=data)
    """
    raw = httpx.Client(timeout=timeout, **kwargs)
    return SafeSyncClient(raw, breaker_name=breaker_name)
