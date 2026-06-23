"""
测试 backend.core.middleware.request_id — 请求追踪中间件
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from backend.core.middleware.request_id import (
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
