"""C1：采集客户端（crawler 的 aiohttp HttpClient / fetch_bytes）接上 circuit_breaker_manager 的 'crawler' 熔断器。

放在 backend/tests/ 顶层（不继承 src/apps/crawler 的 slow 标记），确保 CI 默认配置
（-m "not slow"）下会真正执行，而不是被整体 deselected。

验证：
  1. 成功请求记录成功，熔断器保持闭合。
  2. 连续 5xx 耗尽重试后开闸；开闸后再次请求快速失败且不打网络。
  3. fetch_bytes 失败同样记录到同一熔断器并开闸。

注意：'crawler' 熔断器是全局单例，每个用例前后都复位，避免跨测试污染、也避免
本类用例开闸后影响同会话里后续（被标记为 slow 的）crawler 测试。
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    HttpClient,
    fetch_bytes,
)


class _FakeResponse:
    """模拟 aiohttp.ClientResponse，提供 json()/text()/read()。"""

    def __init__(self, status: int, body: object = None, headers: dict | None = None):
        self.status = status
        self.headers = headers or {}
        self._body = body

    async def json(self):
        if isinstance(self._body, dict):
            return self._body
        if self._body is None:
            return {}
        raise ValueError("Response body is not JSON")

    async def text(self):
        if isinstance(self._body, str):
            return self._body
        if self._body is None:
            return ""
        if isinstance(self._body, bytes):
            return self._body.decode("utf-8", errors="replace")
        return str(self._body)

    async def read(self):
        if isinstance(self._body, bytes):
            return self._body
        if isinstance(self._body, str):
            return self._body.encode("utf-8")
        return b""


class _MockResponseContext:
    """模拟 aiohttp session.get() 返回的 async context manager。"""

    def __init__(self, status: int, body: object = None, headers: dict | None = None, exc: BaseException | None = None):
        self._status = status
        self._body = body
        self._headers = headers or {}
        self._exc = exc

    async def __aenter__(self):
        if self._exc:
            raise self._exc
        return _FakeResponse(self._status, self._body, self._headers)

    async def __aexit__(self, *args):
        pass


def _make_session_get(responses: list):
    """按顺序返回给定响应的 session.get 替代函数；列表耗尽后返回 200 成功。"""
    call_count = [0]

    def _get(url, **kwargs):
        idx = call_count[0]
        call_count[0] += 1
        if idx >= len(responses):
            return _MockResponseContext(200, body={"default": True})
        item = responses[idx]
        if isinstance(item, BaseException):
            raise item
        return item

    _get.call_count = call_count
    return _get


def _make_mock_session(responses_get=None, responses_post=None):
    mock_session = MagicMock()
    mock_session.get = _make_session_get(responses_get or [])
    mock_session.post = _make_session_get(responses_post or [])
    mock_session.closed = False
    return mock_session


class TestCrawlerCircuitBreaker:
    """验证 HttpClient / fetch_bytes 的请求前 check-open 与请求后记录成败。

    已注册配置 failure_threshold=0.5 → 按当前窗口口径单次失败即开闸（1/1=100%），
    故"连续失败开闸"用例只需一次失败请求即可触发。
    """

    @staticmethod
    def _reset() -> None:
        try:
            from backend.src.shared.core.circuit_breaker_manager import reset_breaker

            reset_breaker("crawler")
        except Exception:
            pass

    def setup_method(self) -> None:
        self._reset()

    def teardown_method(self) -> None:
        # 复位全局熔断器，避免开闸状态泄漏到同会话后续测试
        self._reset()

    @pytest.mark.asyncio
    async def test_success_keeps_breaker_closed(self):
        """成功请求应记录成功且熔断器保持闭合。"""
        mock_session = _make_mock_session(responses_get=[_MockResponseContext(200, body={"ok": True})])
        client = HttpClient(delay=0.0, max_retries=1, timeout=10)
        with patch.object(client, "_ensure_session", AsyncMock(return_value=mock_session)):
            result = await client.get_json("https://api.example.com/data")

        assert result == {"ok": True}
        from backend.src.shared.core.circuit_breaker_manager import get_circuit_breaker

        cb = get_circuit_breaker("crawler")
        assert cb is not None and not cb.is_open

    @pytest.mark.asyncio
    async def test_failure_opens_breaker_then_fast_fails(self):
        """连续 5xx 耗尽重试后应开闸；开闸后再次请求快速失败且不打网络。"""
        from backend.src.shared.core.circuit_breaker_manager import get_circuit_breaker

        # 第一次：5 次 503 耗尽重试 → _cb_record(False) → 开闸
        failing = _make_mock_session(responses_get=[_MockResponseContext(503) for _ in range(5)])
        client = HttpClient(delay=0.0, max_retries=5, timeout=10)
        with patch.object(client, "_ensure_session", AsyncMock(return_value=failing)):
            with pytest.raises(RuntimeError, match="Failed after 5 retries"):
                await client.get_json("https://api.example.com/data")

        cb = get_circuit_breaker("crawler")
        assert cb is not None and cb.is_open, "连续 5xx 后应开闸"

        # 第二次：全新 session，断言开闸后快速失败且零网络请求
        fresh = _make_mock_session(responses_get=[_MockResponseContext(200, body={"ok": True})])
        with patch.object(client, "_ensure_session", AsyncMock(return_value=fresh)):
            with pytest.raises(RuntimeError, match="circuit"):
                await client.get_json("https://api.example.com/data")

        assert fresh.get.call_count[0] == 0, "开闸后不应发起任何网络请求（快速失败）"

    @pytest.mark.asyncio
    async def test_fetch_bytes_also_opened_by_failure(self):
        """fetch_bytes 失败同样应记录到同一 'crawler' 熔断器并开闸。"""
        from backend.src.shared.core.circuit_breaker_manager import get_circuit_breaker

        # 给 6 个 503（覆盖 None 策略 3 次重试；若环境存在代理再多一轮也够用）；
        # 同时禁用代理发现，避免已耗尽 mock 后切代理把列表耗尽变成 200 成功
        failing = _make_mock_session(responses_get=[_MockResponseContext(503) for _ in range(6)])
        with (
            patch(
                "backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client.guarded_session"
            ) as mock_gs,
            patch(
                "backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client.discover_proxy",
                return_value=None,
            ),
        ):
            mock_gs.return_value.__aenter__.return_value.get = failing.get
            with pytest.raises(RuntimeError, match="robust GET failed"):
                await fetch_bytes("https://api.example.com/data", retries=3, timeout=10)

        cb = get_circuit_breaker("crawler")
        assert cb is not None and cb.is_open, "fetch_bytes 失败后也应开闸"
