"""
SSE (Server-Sent Events) 公共工具
===================================

提供 SSE 消息格式化、payload 清洗、流任务管理和标准 StreamingResponse 创建。

用法：

    from backend.src.shared.common.sse import sanitize_sse_payload, format_sse_event, SSEStreamManager, create_sse_stream_response

    def my_generator():
        yield format_sse_event({"msg": "hello"}, event="message")

    return create_sse_stream_response(my_generator())
"""

import asyncio
import json
import logging
import threading
from collections.abc import AsyncGenerator, Generator
from typing import Any

from fastapi.responses import StreamingResponse

logger = logging.getLogger(__name__)


# ── Payload 清洗 ─────────────────────────────────────────────────────────────


def sanitize_sse_payload(value: Any) -> Any:
    """递归清洗 SSE payload，处理 numpy/pandas/datetime 等非 JSON 原生类型。"""
    if value is None or isinstance(value, str | int | float | bool):
        return value
    if isinstance(value, dict):
        return {str(key): sanitize_sse_payload(item) for key, item in value.items()}
    if isinstance(value, list | tuple | set):
        return [sanitize_sse_payload(item) for item in value]
    if isinstance(value, type):
        qualified = getattr(value, "__qualname__", None) or getattr(value, "__name__", None)
        module = getattr(value, "__module__", None)
        if module and qualified:
            return f"{module}.{qualified}"
        return qualified or str(value)
    if hasattr(value, "isoformat"):
        try:
            return value.isoformat()
        except Exception as _exc:
            logger.exception("Suppressed error in sse")
            pass
    if hasattr(value, "tolist"):
        try:
            return sanitize_sse_payload(value.tolist())
        except Exception as _exc:
            logger.exception("Suppressed error in sse")
            pass
    if hasattr(value, "item"):
        try:
            return sanitize_sse_payload(value.item())
        except Exception as _exc:
            logger.exception("Suppressed error in sse")
            pass
    if hasattr(value, "__dict__"):
        try:
            return sanitize_sse_payload(vars(value))
        except Exception as _exc:
            logger.exception("Suppressed error in sse")
            pass
    return str(value)


# ── SSE 格式化 ───────────────────────────────────────────────────────────────


def format_sse_event(data: dict[str, Any], event: str = "message") -> str:
    """将字典格式化为 SSE 文本帧。"""
    payload = json.dumps(sanitize_sse_payload(data), ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n"


# ── 流任务管理 ───────────────────────────────────────────────────────────────


class SSEStreamManager:
    """管理 SSE 流式任务的生命周期（注册、取消检查、清理）。"""

    def __init__(self):
        self._tasks: dict[str, dict[str, Any]] = {}

    def register(self, task_id: str) -> threading.Event:
        """注册一个新流任务，返回 cancel_event。"""
        cancel_event = threading.Event()
        self._tasks[task_id] = {
            "cancel_event": cancel_event,
        }
        return cancel_event

    def cleanup(self, task_id: str) -> None:
        """清理已结束的流任务。"""
        self._tasks.pop(task_id, None)

    def is_cancelled(self, task_id: str) -> bool:
        """检查任务是否已被取消。"""
        task_state = self._tasks.get(task_id)
        if not task_state:
            return False
        cancel_event = task_state.get("cancel_event")
        return bool(cancel_event and cancel_event.is_set())

    def assert_not_cancelled(self, task_id: str) -> None:
        """若任务已取消则抛出 asyncio.CancelledError。"""
        if self.is_cancelled(task_id):
            raise asyncio.CancelledError(f"流式任务已取消: {task_id}")

    def get_cancel_event(self, task_id: str) -> threading.Event | None:
        """获取指定任务的 cancel_event（用于 /cancel 端点）。"""
        task_state = self._tasks.get(task_id)
        if task_state:
            return task_state.get("cancel_event")
        return None

    def has_task(self, task_id: str) -> bool:
        """检查任务是否存在。"""
        return task_id in self._tasks


# ── StreamingResponse 工厂 ──────────────────────────────────────────────────


def create_sse_stream_response(
    generator: Generator[str, None, None] | AsyncGenerator[str, None],
) -> StreamingResponse:
    """创建标准 SSE StreamingResponse（统一 headers）。"""
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
