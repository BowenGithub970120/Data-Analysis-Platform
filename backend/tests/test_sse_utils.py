"""
测试 backend.src.shared.common.sse — SSE 公共工具
"""

from __future__ import annotations

import json
import threading
from datetime import datetime

import pytest

from backend.src.shared.common.sse import (
    SSEStreamManager,
    create_sse_stream_response,
    format_sse_event,
    sanitize_sse_payload,
)


class TestSanitizeSsePayload:
    def test_none_returns_none(self):
        assert sanitize_sse_payload(None) is None

    def test_primitives_pass_through(self):
        assert sanitize_sse_payload("hello") == "hello"
        assert sanitize_sse_payload(42) == 42
        assert sanitize_sse_payload(3.14) == 3.14
        assert sanitize_sse_payload(True) is True
        assert sanitize_sse_payload(False) is False

    def test_dict_recursive(self):
        result = sanitize_sse_payload({"a": 1, "b": {"c": 2}})
        assert result == {"a": 1, "b": {"c": 2}}

    def test_list_recursive(self):
        result = sanitize_sse_payload([1, {"a": 2}, [3, 4]])
        assert result == [1, {"a": 2}, [3, 4]]

    def test_tuple_to_list(self):
        result = sanitize_sse_payload((1, 2, 3))
        assert result == [1, 2, 3]

    def test_set_to_list(self):
        result = sanitize_sse_payload({1, 2})
        assert isinstance(result, list)
        assert sorted(result) == [1, 2]

    def test_datetime_isoformat(self):
        dt = datetime(2024, 6, 15, 12, 30, 0)
        result = sanitize_sse_payload(dt)
        assert "2024-06-15" in result

    def test_type_to_qualified_name(self):
        result = sanitize_sse_payload(int)
        assert "int" in result or "builtins.int" in result

    def test_fallback_to_str(self):
        class UnknownType:
            pass

        obj = UnknownType()
        result = sanitize_sse_payload(obj)
        assert isinstance(result, (dict, str))


class TestFormatSseEvent:
    def test_default_event_type(self):
        result = format_sse_event({"msg": "hello"})
        assert result.startswith("event: message\n")
        assert "data:" in result
        assert json.loads(result.split("data: ")[1].strip()) == {"msg": "hello"}

    def test_custom_event_type(self):
        result = format_sse_event({"progress": 50}, event="progress")
        assert result.startswith("event: progress\n")

    def test_non_ascii_content(self):
        result = format_sse_event({"msg": "你好世界"})
        parsed = json.loads(result.split("data: ")[1].strip())
        assert parsed["msg"] == "你好世界"

    def test_ends_with_double_newline(self):
        result = format_sse_event({"x": 1})
        assert result.endswith("\n\n")


class TestSSEStreamManager:
    @pytest.fixture
    def manager(self):
        return SSEStreamManager()

    def test_register_returns_cancel_event(self, manager):
        event = manager.register("task-1")
        assert isinstance(event, threading.Event)
        assert not event.is_set()

    def test_cancel_event_can_be_set(self, manager):
        event = manager.register("task-1")
        event.set()
        assert manager.is_cancelled("task-1")

    def test_is_cancelled_not_registered(self, manager):
        assert not manager.is_cancelled("nonexistent")

    def test_has_task(self, manager):
        manager.register("task-1")
        assert manager.has_task("task-1")
        assert not manager.has_task("task-2")

    def test_cleanup_removes_task(self, manager):
        manager.register("task-1")
        assert manager.has_task("task-1")
        manager.cleanup("task-1")
        assert not manager.has_task("task-1")

    def test_get_cancel_event_returns_none_for_missing(self, manager):
        assert manager.get_cancel_event("nonexistent") is None

    def test_get_cancel_event_returns_event(self, manager):
        event = manager.register("task-1")
        assert manager.get_cancel_event("task-1") is event

    def test_assert_not_cancelled_raises(self, manager):
        event = manager.register("task-1")
        event.set()
        with pytest.raises(BaseException):
            manager.assert_not_cancelled("task-1")

    def test_assert_not_cancelled_succeeds(self, manager):
        manager.register("task-1")
        manager.assert_not_cancelled("task-1")


class TestCreateSseStreamResponse:
    def test_returns_streaming_response_with_correct_headers(self):
        def generator():
            yield 'event: message\ndata: {"x":1}\n\n'

        response = create_sse_stream_response(generator())
        assert response.media_type == "text/event-stream"
        assert response.headers["Cache-Control"] == "no-cache"
        assert response.headers["Connection"] == "keep-alive"
        assert response.headers["X-Accel-Buffering"] == "no"
