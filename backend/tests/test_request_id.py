"""
测试 backend.src.shared.core.middleware.request_id — 请求追踪中间件
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from backend.src.shared.core.middleware.request_id import (
    RequestIdMiddleware,
    _request_id_ctx,
    get_request_id,
)


class TestGetRequestId:
    def test_returns_empty_string_default(self):
        _request_id_ctx.set("")
        assert get_request_id() == ""

    def test_returns_set_value(self):
        _request_id_ctx.set("abc12345")
        assert get_request_id() == "abc12345"

    def test_context_isolation(self):
        _request_id_ctx.set("first")
        assert get_request_id() == "first"
        _request_id_ctx.set("second")
        assert get_request_id() == "second"


class TestRequestIdMiddleware:
    @pytest.fixture
    def middleware(self):
        return RequestIdMiddleware(None)

    @pytest.mark.asyncio
    async def test_generates_new_request_id(self, middleware):
        mock_request = MagicMock()
        mock_request.headers.get.return_value = ""
        mock_request.url.path = "/api/test"
        mock_request.state = MagicMock()

        mock_response = MagicMock()
        mock_response.headers = {}

        async def call_next(request):
            return mock_response

        response = await middleware.dispatch(mock_request, call_next)
        assert "X-Request-ID" in response.headers
        assert len(response.headers["X-Request-ID"]) == 8
        assert mock_request.state.request_id == response.headers["X-Request-ID"]

    @pytest.mark.asyncio
    async def test_passes_through_incoming_request_id(self, middleware):
        mock_request = MagicMock()
        mock_request.headers.get.return_value = "custom-id-1234"
        mock_request.url.path = "/api/test"
        mock_request.state = MagicMock()

        mock_response = MagicMock()
        mock_response.headers = {}

        async def call_next(request):
            return mock_response

        response = await middleware.dispatch(mock_request, call_next)
        assert response.headers["X-Request-ID"] == "custom-id-1234"

    @pytest.mark.asyncio
    async def test_resets_context_after_request(self, middleware):
        _request_id_ctx.set("previous-id")

        mock_request = MagicMock()
        mock_request.headers.get.return_value = ""
        mock_request.url.path = "/api/test"
        mock_request.state = MagicMock()

        mock_response = MagicMock()
        mock_response.headers = {}

        async def call_next(request):
            assert get_request_id() != ""
            return mock_response

        await middleware.dispatch(mock_request, call_next)
        assert get_request_id() == "previous-id"

    @pytest.mark.asyncio
    async def test_resets_context_on_error(self, middleware):
        _request_id_ctx.set("previous")

        mock_request = MagicMock()
        mock_request.headers.get.return_value = ""
        mock_request.url.path = "/api/test"
        mock_request.state = MagicMock()

        async def call_next(request):
            raise RuntimeError("test error")

        try:
            await middleware.dispatch(mock_request, call_next)
        except RuntimeError:
            pass

        assert get_request_id() == "previous"


class TestTraceIdTenantId:
    """trace_id / tenant_id 强制注入（安全设计 P2-7）"""

    @pytest.fixture
    def middleware(self):
        return RequestIdMiddleware(None)

    def _make_request(self, headers: dict | None = None):
        req = MagicMock()
        hdrs = {}

        def _get(key, default=None):
            return hdrs.get(key.lower(), default)

        for k, v in (headers or {}).items():
            hdrs[k.lower()] = v
        req.headers.get.side_effect = _get
        req.url.path = "/api/test"
        req.state = MagicMock()
        return req

    @pytest.mark.asyncio
    async def test_trace_id_from_traceparent(self, middleware):
        req = self._make_request({"traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"})
        mock_resp = MagicMock()
        mock_resp.headers = {}

        async def call_next(request):
            from backend.src.shared.core.middleware.request_id import get_trace_id

            assert get_trace_id() == "4bf92f3577b34da6a3ce929d0e0e4736"
            assert request.state.trace_id == "4bf92f3577b34da6a3ce929d0e0e4736"
            return mock_resp

        await middleware.dispatch(req, call_next)
        assert mock_resp.headers["X-Trace-ID"] == "4bf92f3577b34da6a3ce929d0e0e4736"

    @pytest.mark.asyncio
    async def test_trace_id_falls_back_to_request_id(self, middleware):
        req = self._make_request({})
        mock_resp = MagicMock()
        mock_resp.headers = {}

        async def call_next(request):
            from backend.src.shared.core.middleware.request_id import get_trace_id

            assert get_trace_id() == request.state.request_id
            return mock_resp

        await middleware.dispatch(req, call_next)

    @pytest.mark.asyncio
    async def test_tenant_id_default_and_header(self, middleware):
        from backend.src.shared.core.middleware.request_id import get_tenant_id

        # 默认单租户
        req = self._make_request({})
        resp1 = MagicMock()
        resp1.headers = {}

        async def call_next_1(request):
            assert get_tenant_id() == "default"
            return resp1

        await middleware.dispatch(req, call_next_1)

        # 显式租户头
        req2 = self._make_request({"X-Tenant-ID": "acme"})
        resp2 = MagicMock()
        resp2.headers = {}

        async def call_next_2(request):
            assert get_tenant_id() == "acme"
            assert request.state.tenant_id == "acme"
            return resp2

        await middleware.dispatch(req2, call_next_2)
