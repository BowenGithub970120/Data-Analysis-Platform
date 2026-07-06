"""异步 HTTP 客户端 —— 重试 + 限速 + 超时。

迁移自 cattle_global/src/common/http.py，
改为 asyncio + aiohttp，保持与原有 HttpClient 相同的语义。
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)


class TransientError(Exception):
    """可重试的临时错误（429/5xx）。"""


class HttpClient:
    """异步 HTTP 客户端，支持自动重试 + 请求间隔限速。

    Usage:
        client = HttpClient(delay=1.0, max_retries=5, timeout=30)
        data = await client.get_json("https://api.example.com/data")
        text = await client.get_text("https://example.com/page")
        raw  = await client.get_bytes("https://example.com/file.csv")
    """

    def __init__(
        self,
        delay: float = 1.0,
        max_retries: int = 5,
        timeout: float = 30,
        user_agent: str = "cattle-global/1.0",
    ) -> None:
        self.delay = delay
        self.max_retries = max_retries
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.user_agent = user_agent

    async def get_text(self, url: str, params: dict | None = None) -> str:
        r = await self._request("GET", url, params=params)
        return await r.text()

    async def get_json(self, url: str, params: dict | None = None) -> Any:
        r = await self._request("GET", url, params=params)
        return await r.json()

    async def get_bytes(self, url: str, params: dict | None = None) -> bytes:
        r = await self._request("GET", url, params=params)
        return await r.read()

    async def post_json(self, url: str, params: dict | None = None, json_body: dict | None = None) -> Any:
        r = await self._request("POST", url, params=params, json_body=json_body)
        return await r.json()

    async def _request(
        self,
        method: str,
        url: str,
        params: dict | None = None,
        json_body: dict | None = None,
    ) -> aiohttp.ClientResponse:
        headers = {"User-Agent": self.user_agent}
        attempt = 0
        last_err: Exception | None = None

        while attempt < self.max_retries:
            try:
                async with aiohttp.ClientSession(timeout=self.timeout, headers=headers) as session:
                    if method == "GET":
                        async with session.get(url, params=params) as r:
                            await self._check_status(r, url)
                            await asyncio.sleep(self.delay)
                            return r
                    elif method == "POST":
                        async with session.post(url, params=params, json=json_body) as r:
                            await self._check_status(r, url)
                            await asyncio.sleep(self.delay)
                            return r
                    else:
                        raise ValueError(f"Unsupported method: {method}")
            except (aiohttp.ClientError, TransientError, asyncio.TimeoutError) as e:
                last_err = e
                attempt += 1
                wait = min(2**attempt, 30)
                logger.warning(
                    "HTTP %s %s attempt %d/%d failed: %s; retry in %ds", method, url, attempt, self.max_retries, e, wait
                )
                await asyncio.sleep(wait)

        raise RuntimeError(f"Failed after {self.max_retries} retries: {url}; last={last_err}")

    @staticmethod
    async def _check_status(r: aiohttp.ClientResponse, url: str) -> None:
        if r.status in (429, 500, 502, 503, 504):
            raise TransientError(f"HTTP {r.status} for {url}")
        r.raise_for_status()
