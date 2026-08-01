"""G3: HTTP 错误处理 Mock 测试。

测试 HttpClient 重试逻辑、adapter 层 HTTP 错误处理、
以及 collector 层异常传播到 FetchResult。

覆盖三个层次：
  - TestHttpClientErrorPropagation: HttpClient._request_body 重试逻辑
  - TestAdapterHttpErrorHandling: climate_adapter 级 HTTP 错误处理
  - TestCollectorHttpErrorPropagationToFetchResult: collector 层异常传播

所有测试使用 unittest.mock 模拟 aiohttp，无需网络连接。
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    HttpClient,
)

# ══════════════════════════════════════════════════════════════════════════════
# 辅助：Mock aiohttp 的 async context manager
# ══════════════════════════════════════════════════════════════════════════════
#
# aiohttp 的 session.get() 用法：
#   async with session.get(url) as r:
#       data = await r.json()
#
# session.get() 返回一个对象，该对象同时支持 async context manager 协议
# （即实现了 __aenter__ / __aexit__）。它不是 async 方法，而是普通方法。
# __aenter__ 返回一个 ClientResponse 对象。
#
# 因此我们的 mock 需要：
#   - session.get 是一个普通函数，返回 _MockResponseContext
#   - _MockResponseContext 是 async context manager (__aenter__ / __aexit__)
#   - __aenter__ 返回 _FakeResponse (模拟 ClientResponse)


class _FakeResponse:
    """模拟 aiohttp.ClientResponse，提供 json()/text()/read() 方法。"""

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
    """模拟 aiohttp session.get() 返回的 async context manager。

    支持：async with mock_session.get(url) as r: ...

    session.get 是普通方法，返回此对象。Python 的 async with 会调用
    __aenter__，返回 _FakeResponse。
    """

    def __init__(self, status: int, body: object = None, headers: dict | None = None,
                 exc: BaseException | None = None):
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
    """创建一个 session.get 替代函数，按顺序返回给定的响应。

    session.get 是一个普通函数（不是 async），返回 _MockResponseContext。
    这匹配 aiohttp.ClientSession.get 的语义。

    Args:
        responses: list of (_MockResponseContext | Exception)
                   每个元素可以是 _MockResponseContext（正常响应）
                   或 Exception（模拟网络错误）

    Returns:
        普通函数，按顺序返回 responses 中的内容
    """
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

    _get.call_count = call_count  # 暴露计数器以便断言
    return _get


def _make_mock_session(responses_get=None, responses_post=None):
    """创建完整的 mock aiohttp.ClientSession。

    Returns:
        MagicMock，其 get/post 属性为响应函数
    """
    mock_session = MagicMock()
    mock_session.get = _make_session_get(responses_get or [])
    mock_session.post = _make_session_get(responses_post or [])
    mock_session.closed = False
    return mock_session


# ══════════════════════════════════════════════════════════════════════════════
# TestHttpClientErrorPropagation — HttpClient 重试逻辑（9 个用例）
# ══════════════════════════════════════════════════════════════════════════════


class TestHttpClientErrorPropagation:
    """验证 HttpClient._request_body 的错误处理和重试行为。

    重试策略：
      - 429 / 5xx → 抛出 TransientError → 触发重试（最多 max_retries 次）
      - 4xx（非 429）→ 抛出 ValueError → 不重试
      - 连接错误 → 重试并重建 session
      - 超时 → 重试
    """

    @pytest.mark.asyncio
    async def test_429_triggers_retry_and_eventually_fails(self):
        """Mock 连续 5 次返回 429，验证抛出 RuntimeError("Failed after 5 retries")。"""
        responses = [_MockResponseContext(429) for _ in range(5)]
        mock_session = _make_mock_session(responses_get=responses)

        client = HttpClient(delay=0.0, max_retries=5, timeout=10)
        with patch.object(client, "_ensure_session", AsyncMock(return_value=mock_session)):
            with pytest.raises(RuntimeError, match="Failed after 5 retries"):
                await client.get_json("https://api.example.com/data")

        assert mock_session.get.call_count[0] == 5

    @pytest.mark.asyncio
    async def test_503_triggers_retry_and_eventually_fails(self):
        """Mock 连续 5 次返回 503，验证抛出 RuntimeError。"""
        responses = [_MockResponseContext(503) for _ in range(5)]
        mock_session = _make_mock_session(responses_get=responses)

        client = HttpClient(delay=0.0, max_retries=5, timeout=10)
        with patch.object(client, "_ensure_session", AsyncMock(return_value=mock_session)):
            with pytest.raises(RuntimeError, match="Failed after 5 retries"):
                await client.get_json("https://api.example.com/data")

        assert mock_session.get.call_count[0] == 5

    @pytest.mark.asyncio
    async def test_500_then_200_succeeds_on_retry(self):
        """Mock 返回 500(1次) → 200，验证最终成功。"""
        responses = [
            _MockResponseContext(500),
            _MockResponseContext(200, body={"success": True}),
        ]
        mock_session = _make_mock_session(responses_get=responses)

        client = HttpClient(delay=0.0, max_retries=5, timeout=10)
        with patch.object(client, "_ensure_session", AsyncMock(return_value=mock_session)):
            result = await client.get_json("https://api.example.com/data")

        assert result == {"success": True}
        assert mock_session.get.call_count[0] == 2

    @pytest.mark.asyncio
    async def test_404_does_not_retry(self):
        """Mock 返回 404，验证抛出 ValueError，不重试。"""
        mock_session = _make_mock_session(responses_get=[_MockResponseContext(404)])

        client = HttpClient(delay=0.0, max_retries=5, timeout=10)
        with patch.object(client, "_ensure_session", AsyncMock(return_value=mock_session)):
            with pytest.raises(ValueError, match="HTTP 404"):
                await client.get_json("https://api.example.com/missing")

        assert mock_session.get.call_count[0] == 1

    @pytest.mark.asyncio
    async def test_403_does_not_retry(self):
        """Mock 返回 403，验证抛出 ValueError，不重试。"""
        mock_session = _make_mock_session(responses_get=[_MockResponseContext(403)])

        client = HttpClient(delay=0.0, max_retries=5, timeout=10)
        with patch.object(client, "_ensure_session", AsyncMock(return_value=mock_session)):
            with pytest.raises(ValueError, match="HTTP 403"):
                await client.get_json("https://api.example.com/forbidden")

        assert mock_session.get.call_count[0] == 1

    @pytest.mark.asyncio
    async def test_connection_error_triggers_retry(self):
        """Mock aiohttp.ClientConnectionError，验证重试并重建 session。"""
        conn_error = aiohttp.ClientConnectionError("Connection refused")
        responses = [
            conn_error,
            conn_error,
            conn_error,
            _MockResponseContext(200, body={"data": "ok"}),
        ]
        mock_session = _make_mock_session(responses_get=responses)

        client = HttpClient(delay=0.0, max_retries=5, timeout=10)
        close_called = []

        async def _mock_close():
            close_called.append(True)

        with patch.object(client, "_ensure_session", AsyncMock(return_value=mock_session)):
            with patch.object(client, "close", _mock_close):
                result = await client.get_json("https://api.example.com/data")

        assert result == {"data": "ok"}
        # 连接错误时应调用 close() 重建 session
        assert len(close_called) >= 1

    @pytest.mark.asyncio
    async def test_timeout_triggers_retry(self):
        """Mock asyncio.TimeoutError，验证重试达到 max_retries。"""
        timeout_err = asyncio.TimeoutError("Request timed out")
        responses = [timeout_err for _ in range(3)]
        mock_session = _make_mock_session(responses_get=responses)

        client = HttpClient(delay=0.0, max_retries=3, timeout=10)
        with patch.object(client, "_ensure_session", AsyncMock(return_value=mock_session)):
            with pytest.raises(RuntimeError, match="Failed after 3 retries"):
                await client.get_json("https://api.example.com/data")

        assert mock_session.get.call_count[0] == 3

    @pytest.mark.asyncio
    async def test_200_returns_parsed_body(self):
        """Mock 200 + JSON，验证返回解析后的 dict。"""
        expected = {"key": "value", "nested": {"a": 1, "b": 2}}
        mock_session = _make_mock_session(
            responses_get=[_MockResponseContext(200, body=expected)]
        )

        client = HttpClient(delay=0.0, max_retries=5, timeout=10)
        with patch.object(client, "_ensure_session", AsyncMock(return_value=mock_session)):
            result = await client.get_json("https://api.example.com/data")

        assert result == expected
        assert mock_session.get.call_count[0] == 1

    @pytest.mark.asyncio
    async def test_rate_limit_with_retry_after_header(self):
        """Mock 429 + Retry-After: 5 header，验证等待后重试成功。"""
        responses = [
            _MockResponseContext(429, headers={"Retry-After": "5"}),
            _MockResponseContext(200, body={"recovered": True}),
        ]
        mock_session = _make_mock_session(responses_get=responses)

        client = HttpClient(delay=0.0, max_retries=5, timeout=10)

        with patch.object(client, "_ensure_session", AsyncMock(return_value=mock_session)):
            sleep_calls = []

            async def _track_sleep(duration):
                sleep_calls.append(duration)

            with patch("asyncio.sleep", _track_sleep):
                result = await client.get_json("https://api.example.com/data")

        assert result == {"recovered": True}
        assert mock_session.get.call_count[0] == 2
        # 重试之间有 sleep：delay(0) + wait(min(60*1, 120)=60)
        assert len(sleep_calls) >= 2


# ══════════════════════════════════════════════════════════════════════════════
# TestAdapterHttpErrorHandling — adapter 层 HTTP 错误处理（3 个用例）
# ══════════════════════════════════════════════════════════════════════════════


class TestAdapterHttpErrorHandling:
    """验证 climate_adapter.fetch_climate 级别的 HTTP 错误处理。

    fetch_climate 使用 aiohttp.ClientSession 直接发起请求，
    逐指数处理，单个指数失败不中断其他指数的采集。
    """

    @staticmethod
    def _get_testable_indices(count: int = 3) -> list[dict]:
        """获取前 N 个可测试的 climate indices（非 skip、非 deprecated）。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.climate_adapter import (
            CLIMATE_INDICES,
        )
        return [
            idx for idx in CLIMATE_INDICES
            if idx["parser"] not in ("skip_html", "skip_large") and not idx.get("deprecated")
        ][:count]

    @pytest.mark.asyncio
    async def test_climate_adapter_handles_404_for_one_index(self):
        """Mock 第一个 index URL 404，其余正常，验证 errors >= 1 且不中断。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.climate_adapter import (
            fetch_climate,
        )

        test_indices = self._get_testable_indices(3)
        if len(test_indices) < 2:
            pytest.skip("Not enough testable climate indices")

        import sqlite3
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            conn = sqlite3.connect(db_path)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS fetch_state (
                    source TEXT, dataset TEXT, slice_key TEXT,
                    completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
                    updated_at TEXT,
                    PRIMARY KEY (source, dataset, slice_key)
                )
            """)
            conn.commit()
            conn.close()

            call_index = [0]

            def _get(url, **kwargs):
                idx = call_index[0]
                call_index[0] += 1
                if idx == 0:
                    return _MockResponseContext(404)
                else:
                    return _MockResponseContext(
                        200,
                        body="2024  26.5  27.0  28.1  29.0  28.5  27.8  27.2  26.8  26.5  26.0  25.5  25.0",
                    )

            mock_session = MagicMock()
            mock_session.get = _get
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)

            with patch(
                "backend.src.apps.crawler.cattle_global.infrastructure.adapters.climate_adapter.CLIMATE_INDICES",
                test_indices,
            ):
                with patch("aiohttp.ClientSession", return_value=mock_session):
                    result = await fetch_climate(db_path, full_refresh=True)

            assert result["errors"] >= 1, f"Expected errors >= 1, got {result}"
            assert result["inserted"] >= 0

        finally:
            import os
            try:
                os.unlink(db_path)
            except OSError:
                pass

    @pytest.mark.asyncio
    async def test_climate_adapter_handles_network_timeout(self):
        """Mock asyncio.TimeoutError，验证单个 index 标记 error 不中断其他。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.climate_adapter import (
            fetch_climate,
        )

        test_indices = self._get_testable_indices(3)
        if len(test_indices) < 2:
            pytest.skip("Not enough testable climate indices")

        import sqlite3
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            conn = sqlite3.connect(db_path)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS fetch_state (
                    source TEXT, dataset TEXT, slice_key TEXT,
                    completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
                    updated_at TEXT,
                    PRIMARY KEY (source, dataset, slice_key)
                )
            """)
            conn.commit()
            conn.close()

            call_index = [0]

            def _get(url, **kwargs):
                idx = call_index[0]
                call_index[0] += 1
                if idx == 1:
                    raise asyncio.TimeoutError("Connection timed out")
                else:
                    return _MockResponseContext(
                        200,
                        body="2024  26.5  27.0  28.1  29.0  28.5  27.8  27.2  26.8  26.5  26.0  25.5  25.0",
                    )

            mock_session = MagicMock()
            mock_session.get = _get
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)

            with patch(
                "backend.src.apps.crawler.cattle_global.infrastructure.adapters.climate_adapter.CLIMATE_INDICES",
                test_indices,
            ):
                with patch("aiohttp.ClientSession", return_value=mock_session):
                    result = await fetch_climate(db_path, full_refresh=True)

            assert result["errors"] >= 1, f"Expected errors >= 1, got {result}"
            # 第一个 index 正常、第二个超时、第三个正常 → inserted > 0
            assert result["inserted"] > 0, f"Expected inserted > 0, got {result}"

        finally:
            import os
            try:
                os.unlink(db_path)
            except OSError:
                pass

    @pytest.mark.asyncio
    async def test_climate_adapter_handles_empty_response_body(self):
        """Mock 200 + 空 body，验证不报错且不标记完成。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.adapters.climate_adapter import (
            fetch_climate,
        )

        test_indices = self._get_testable_indices(1)
        if not test_indices:
            pytest.skip("No testable climate indices")

        import sqlite3
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            conn = sqlite3.connect(db_path)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS fetch_state (
                    source TEXT, dataset TEXT, slice_key TEXT,
                    completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
                    updated_at TEXT,
                    PRIMARY KEY (source, dataset, slice_key)
                )
            """)
            conn.commit()
            conn.close()

            def _get(url, **kwargs):
                return _MockResponseContext(200, body="")

            mock_session = MagicMock()
            mock_session.get = _get
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)

            with patch(
                "backend.src.apps.crawler.cattle_global.infrastructure.adapters.climate_adapter.CLIMATE_INDICES",
                test_indices,
            ):
                with patch("aiohttp.ClientSession", return_value=mock_session):
                    result = await fetch_climate(db_path, full_refresh=True)

            # 空 body 解析不出数据 → inserted == 0，不报错
            assert result["inserted"] == 0, f"Expected 0 inserted for empty body, got {result}"
            assert result["errors"] == 0, f"Expected 0 errors for empty body, got {result}"

            # 验证 fetch_state 中该 index 的 completed 字段
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            cur = conn.execute(
                "SELECT completed FROM fetch_state WHERE source=? AND dataset=?",
                ("climate", test_indices[0]["key"]),
            )
            row = cur.fetchone()
            if row:
                assert row["completed"] == 0, "Empty body should NOT mark fetch_state as completed"
            conn.close()

        finally:
            import os
            try:
                os.unlink(db_path)
            except OSError:
                pass


# ══════════════════════════════════════════════════════════════════════════════
# TestCollectorHttpErrorPropagationToFetchResult — collector 层异常传播（3 个用例）
# ══════════════════════════════════════════════════════════════════════════════


class TestCollectorHttpErrorPropagationToFetchResult:
    """验证 collector 层正确捕获 adapter 异常并反映到 FetchResult。

    关键断言：
      - adapter 异常 → FetchResult.success == False
      - adapter 异常 → rows_errors > 0
      - adapter 返回的 errors 字段应映射到 rows_errors
    """

    @pytest.mark.asyncio
    async def test_collector_catches_adapter_exception_and_sets_failure(self):
        """Mock fetch_mars 抛 RuntimeError，验证 FetchResult.success == False 且 rows_errors >= 1。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.collectors.mars_collector import (
            MARSCollector,
        )

        # mars_collector.py L53 处: from ...mars_adapter import fetch_mars
        # patch 目标应该是 mars_collector 模块中的 fetch_mars 引用
        with patch(
            "backend.src.apps.crawler.cattle_global.infrastructure.adapters.mars_adapter.fetch_mars",
            side_effect=RuntimeError("Simulated adapter failure"),
        ):
            collector = MARSCollector()
            with patch.object(
                type(collector),
                "_source_db_path",
                new_callable=lambda: property(lambda self: ":memory:"),
            ):
                result = await collector._fetch_external(full_refresh=False)

        assert result.success is False, f"Expected success=False, got {result}"
        assert result.rows_errors >= 1, (
            f"rows_errors should be >= 1 when adapter throws, got {result.rows_errors}"
        )

    @pytest.mark.asyncio
    async def test_collector_maps_adapter_errors_to_rows_errors(self):
        """Mock fetch_mars 返回 {"inserted":10, "errors":3}，验证 rows_errors == 3。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.collectors.mars_collector import (
            MARSCollector,
        )

        with patch(
            "backend.src.apps.crawler.cattle_global.infrastructure.adapters.mars_adapter.fetch_mars",
            return_value={"inserted": 10, "skipped": 5, "errors": 3},
        ):
            collector = MARSCollector()
            with patch.object(
                type(collector),
                "_source_db_path",
                new_callable=lambda: property(lambda self: ":memory:"),
            ):
                result = await collector._fetch_external(full_refresh=False)

        assert result.rows_inserted == 10
        assert result.rows_skipped == 5
        assert result.rows_errors == 3

    @pytest.mark.asyncio
    async def test_collector_sets_rows_errors_on_adapter_exception(self):
        """Mock fetch_mars 抛 Exception，验证 rows_errors >= 1。

        验证 MARSCollector._fetch_external 的 except 分支（L67-72）。
        """
        from backend.src.apps.crawler.cattle_global.infrastructure.collectors.mars_collector import (
            MARSCollector,
        )

        with patch(
            "backend.src.apps.crawler.cattle_global.infrastructure.adapters.mars_adapter.fetch_mars",
            side_effect=Exception("Unexpected adapter crash"),
        ):
            collector = MARSCollector()
            with patch.object(
                type(collector),
                "_source_db_path",
                new_callable=lambda: property(lambda self: ":memory:"),
            ):
                result = await collector._fetch_external(full_refresh=False)

        assert result.success is False
        assert result.rows_errors >= 1, (
            f"rows_errors should be >= 1 when adapter throws, got {result.rows_errors}"
        )


# ══════════════════════════════════════════════════════════════════════════════
# 补充测试：HttpClient 其他方法
# ══════════════════════════════════════════════════════════════════════════════


class TestHttpClientAdditional:
    """HttpClient 的补充测试：get_text, get_bytes, post_json, 边界情况。"""

    @pytest.mark.asyncio
    async def test_get_text_returns_string(self):
        """get_text 应返回文本字符串。"""
        expected_text = "<html><body>Hello World</body></html>"
        mock_session = _make_mock_session(
            responses_get=[_MockResponseContext(200, body=expected_text)]
        )

        client = HttpClient(delay=0.0, max_retries=3, timeout=10)
        with patch.object(client, "_ensure_session", AsyncMock(return_value=mock_session)):
            result = await client.get_text("https://example.com/page")

        assert result == expected_text

    @pytest.mark.asyncio
    async def test_get_bytes_returns_bytes(self):
        """get_bytes 应返回 bytes。"""
        expected_bytes = b"\x00\x01\x02\x03\xff\xfe"
        mock_session = _make_mock_session(
            responses_get=[_MockResponseContext(200, body=expected_bytes)]
        )

        client = HttpClient(delay=0.0, max_retries=3, timeout=10)
        with patch.object(client, "_ensure_session", AsyncMock(return_value=mock_session)):
            result = await client.get_bytes("https://example.com/file.bin")

        assert result == expected_bytes

    @pytest.mark.asyncio
    async def test_post_json_works(self):
        """post_json 应发送 POST 请求并返回 JSON。"""
        expected = {"created": True, "id": 42}
        mock_session = _make_mock_session(
            responses_post=[_MockResponseContext(200, body=expected)]
        )

        client = HttpClient(delay=0.0, max_retries=3, timeout=10)
        with patch.object(client, "_ensure_session", AsyncMock(return_value=mock_session)):
            result = await client.post_json(
                "https://api.example.com/create",
                json_body={"name": "test"},
            )

        assert result == expected
        assert mock_session.post.call_count[0] == 1

    @pytest.mark.asyncio
    async def test_unsupported_method_raises_value_error(self):
        """不支持的 HTTP 方法应抛出 ValueError。"""
        client = HttpClient(delay=0.0, max_retries=3, timeout=10)
        mock_session = _make_mock_session()

        with patch.object(client, "_ensure_session", AsyncMock(return_value=mock_session)):
            with pytest.raises(ValueError, match="Unsupported method"):
                await client._request_body("DELETE", "https://example.com", as_json=True)

    @pytest.mark.asyncio
    async def test_ensure_session_creates_new_session_when_closed(self):
        """_ensure_session 在 session 已关闭时应创建新 session。"""
        client = HttpClient(delay=0.0, max_retries=3, timeout=10)

        session1 = await client._ensure_session()
        assert session1 is not None
        assert not session1.closed

        # 关闭 session
        await client.close()
        assert client._session is None

        # 再次获取 session，应创建新的
        session2 = await client._ensure_session()
        assert session2 is not None
        assert session2 is not session1

        await client.close()

    @pytest.mark.asyncio
    async def test_502_status_all_retries_exhausted(self):
        """502 也应触发重试。验证 502 重试后最终失败。"""
        responses = [_MockResponseContext(502) for _ in range(5)]
        mock_session = _make_mock_session(responses_get=responses)

        client = HttpClient(delay=0.0, max_retries=5, timeout=10)
        with patch.object(client, "_ensure_session", AsyncMock(return_value=mock_session)):
            with pytest.raises(RuntimeError, match="Failed after 5 retries"):
                await client.get_json("https://api.example.com/data")

        assert mock_session.get.call_count[0] == 5
