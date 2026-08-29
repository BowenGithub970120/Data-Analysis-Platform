"""异步 HTTP 客户端 —— 重试 + 限速 + 超时。

迁移自 cattle_global/src/common/http.py，
改为 asyncio + aiohttp，保持与原有 HttpClient 相同的语义。

P1-8: 统一指数退避重试策略（max_retries=3, backoff_factor=1s）。
"""

from __future__ import annotations

import asyncio
import logging
import os as _os
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

# 429 专用退避基数（秒）：配额型限流需分钟级冷却，与 5xx 的秒级退避区分
RATE_LIMIT_BACKOFF_FACTOR: float = 30.0


class TransientError(Exception):
    """可重试的临时错误（429/5xx）。"""


class RateLimitError(TransientError, RuntimeError):
    """429 限流错误。

    与 5xx 不同，429 通常是**配额型**限流（如 UN Comtrade 匿名端点按小时配额），
    秒级退避只会持续撞墙，需要分钟级冷却；重试耗尽后调用方应中止本轮扫描，
    而不是继续遍历剩余切片。继承 RuntimeError 以兼容既有 except RuntimeError 分支。
    """


class HttpClient:
    """异步 HTTP 客户端，支持指数退避重试 + 请求间隔限速 + 代理。

    P1-8 统一重试策略：
    - max_retries=3（可通过环境变量 HTTP_MAX_RETRIES 覆盖）
    - backoff_factor=1.0s（指数退避: delay = backoff_factor * (2 ** (attempt-1))）
    - 最大等待时间 capped 在 120s

    Usage:
        client = HttpClient(delay=1.0, max_retries=3, timeout=30)
        data = await client.get_json("https://api.example.com/data")
        text = await client.get_text("https://example.com/page")
        raw  = await client.get_bytes("https://example.com/file.csv")

        # 使用代理（从环境变量读取）
        client = HttpClient(delay=2.0, proxy=os.environ.get("PROXY_HTTP"))

    会话管理：内部复用同一个 ClientSession 以提高效率。
    调用方在完成所有请求后应调用 await client.close() 释放资源。
    """

    # P1-8: 环境变量覆盖默认重试次数
    _DEFAULT_MAX_RETRIES: int = int(_os.environ.get("HTTP_MAX_RETRIES", "3"))

    def __init__(
        self,
        delay: float = 1.0,
        max_retries: int | None = None,
        timeout: float = 30,
        user_agent: str = "cattle-global/1.0",
        extra_headers: dict | None = None,
        proxy: str | None = None,
        backoff_factor: float = 1.0,
    ) -> None:
        self.delay = delay
        self.max_retries = max_retries if max_retries is not None else self._DEFAULT_MAX_RETRIES
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.user_agent = user_agent
        self.extra_headers = extra_headers or {}
        self._proxy: str | None = proxy
        self._session: aiohttp.ClientSession | None = None
        self._headers: dict | None = None
        self._backoff_factor = backoff_factor

    async def _ensure_session(self) -> aiohttp.ClientSession:
        """延迟创建并缓存 ClientSession。"""
        if self._session is None or self._session.closed:
            connector = aiohttp.TCPConnector(limit=1, force_close=False, enable_cleanup_closed=True)
            self._headers = {"User-Agent": self.user_agent}
            self._headers.update(self.extra_headers)
            self._session = aiohttp.ClientSession(
                timeout=self.timeout,
                headers=self._headers,
                connector=connector,
            )
        return self._session

    async def close(self) -> None:
        """关闭内部 session（调用方在不再使用时调用）。"""
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None

    def __del__(self) -> None:
        """Fallback: try to close the session synchronously on GC."""
        if self._session and not self._session.closed:
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    loop.create_task(self._session.close())
                else:
                    loop.run_until_complete(self._session.close())
            except Exception:
                logger.exception("Unexpected error in http_client")

                pass

    async def get_text(self, url: str, params: dict | None = None) -> str:
        return await self._request_body("GET", url, params=params, as_text=True)

    async def get_json(self, url: str, params: dict | None = None) -> Any:
        return await self._request_body("GET", url, params=params, as_json=True)

    async def get_bytes(self, url: str, params: dict | None = None) -> bytes:
        return await self._request_body("GET", url, params=params, as_bytes=True)

    async def post_json(self, url: str, params: dict | None = None, json_body: dict | None = None) -> Any:
        return await self._request_body("POST", url, params=params, json_body=json_body, as_json=True)

    async def _request_body(
        self,
        method: str,
        url: str,
        params: dict | None = None,
        json_body: dict | None = None,
        as_text: bool = False,
        as_json: bool = False,
        as_bytes: bool = False,
    ) -> Any:
        """Execute request with retry and return the parsed body.

        Reads the response body while the session/response context is still
        open, then returns the parsed result. This avoids the "Connection
        closed" issue when returning a ClientResponse that has already been
        released by its context manager.
        """
        attempt = 0
        last_err: Exception | None = None

        while attempt < self.max_retries:
            session = await self._ensure_session()
            try:
                if method == "GET":
                    async with session.get(url, params=params, proxy=self._proxy) as r:
                        await self._check_status(r, url)
                        body = await self._read_body(r, as_text, as_json, as_bytes)
                elif method == "POST":
                    async with session.post(url, params=params, json=json_body, proxy=self._proxy) as r:
                        await self._check_status(r, url)
                        body = await self._read_body(r, as_text, as_json, as_bytes)
                else:
                    raise ValueError(f"Unsupported method: {method}")

                await asyncio.sleep(self.delay)
                return body

            except (aiohttp.ClientError, TransientError, asyncio.TimeoutError) as e:
                last_err = e
                attempt += 1
                # P1-8: 指数退避重试 — delay = backoff_factor * (2 ** (attempt-1)), capped at 120s
                if isinstance(e, RateLimitError):
                    # 429 为配额型限流：秒级退避无效，改用分钟级冷却（30/60/120…s）
                    wait = min(RATE_LIMIT_BACKOFF_FACTOR * (2 ** (attempt - 1)), 300)
                else:
                    wait = min(self._backoff_factor * (2 ** (attempt - 1)), 120)
                logger.warning(
                    "HTTP %s %s attempt %d/%d failed: %s; retry in %.1fs (backoff=%.1fs)",
                    method,
                    url,
                    attempt,
                    self.max_retries,
                    e,
                    wait,
                    self._backoff_factor,
                )
                # On connection errors, recreate the session
                if isinstance(e, aiohttp.ClientConnectionError):
                    await self.close()
                await asyncio.sleep(wait)

        if isinstance(last_err, RateLimitError):
            raise RateLimitError(
                f"Rate limited after {self.max_retries} retries: {url}; last={last_err}"
            )
        raise RuntimeError(f"Failed after {self.max_retries} retries: {url}; last={last_err}")

    @staticmethod
    async def _read_body(
        r: aiohttp.ClientResponse,
        as_text: bool,
        as_json: bool,
        as_bytes: bool,
    ) -> Any:
        if as_text:
            return await r.text()
        if as_json:
            return await r.json()
        if as_bytes:
            return await r.read()
        raise ValueError("No body reader specified")

    @staticmethod
    async def _check_status(r: aiohttp.ClientResponse, url: str) -> None:
        if r.status in (500, 502, 503, 504):
            raise TransientError(f"HTTP {r.status} for {url}")
        if r.status == 429:
            # Rate limited — 配额型限流，走 RateLimitError 的分钟级退避
            raise RateLimitError(f"HTTP 429 (rate limited) for {url}")
        if r.status >= 400:
            # 4xx (except 429) — 不可恢复的永久错误，不重试
            # 抛出 ValueError 而非 ClientResponseError，避免被重试逻辑捕获
            raise ValueError(f"HTTP {r.status} for {url}")
