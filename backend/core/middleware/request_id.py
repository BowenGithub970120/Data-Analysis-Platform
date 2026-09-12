"""
请求追踪中间件

为每个 HTTP 请求注入唯一的 X-Request-ID，并通过 structlog contextvars
在整个请求链路中自动携带 request_id，实现端到端追踪。

特性：
- 自动生成 UUID v4 作为 request_id（短格式：前 8 位）
- 支持客户端传入 X-Request-ID（透传上游追踪 ID）
- 自动注入到 structlog contextvars（所有后续日志自动携带）
- 注入到 request.state.request_id（路由中可直接访问）
- 响应头返回 X-Request-ID
"""

import logging
import uuid
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger(__name__)

# ── 上下文变量：跨 async 调用携带 request_id ──────────────────────────────────
_request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")


def get_request_id() -> str:
    """获取当前请求的 request_id（可在任意位置调用）。

    在中间件、路由、服务层、事件处理器中均可使用：
        request_id = get_request_id()
        logger.info("处理请求", request_id=request_id)
    """
    return _request_id_ctx.get("")


# ── trace_id / tenant_id 上下文（结构化日志强制注入，安全设计 P2-7）──────────
_trace_id_ctx: ContextVar[str] = ContextVar("trace_id", default="")
_tenant_id_ctx: ContextVar[str] = ContextVar("tenant_id", default="")


def get_trace_id() -> str:
    """获取当前请求的 trace_id（非 HTTP 上下文返回空串）。

    来源优先级：W3C traceparent → X-Trace-ID 头 → 退化为 request_id。
    """
    return _trace_id_ctx.get("")


def get_tenant_id() -> str:
    """获取当前请求的 tenant_id（非 HTTP 上下文返回空串；多租户接入点预留）。"""
    return _tenant_id_ctx.get("")


def _extract_trace_id(request: Request) -> str | None:
    """从请求头提取分布式追踪 ID。

    - W3C Trace Context: `traceparent: 00-<32位trace>-<16位span>-<flags>`
    - 兼容: `X-Trace-ID`
    """
    traceparent = request.headers.get("traceparent")
    if traceparent:
        parts = traceparent.split("-")
        if len(parts) >= 3 and len(parts[1]) == 32:
            return parts[1]
    return request.headers.get("X-Trace-ID")


class RequestIdMiddleware(BaseHTTPMiddleware):
    """请求追踪中间件：注入 X-Request-ID 并绑定 structlog contextvars。"""

    # 无需追踪的路径前缀（保留供将来使用）
    _SKIP_PREFIXES = ("/docs", "/redoc", "/openapi", "/favicon.ico", "/health")

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path  # noqa: F841

        # ── 生成或透传 request_id ──────────────────────────────────────────
        incoming_id = request.headers.get("X-Request-ID", "")
        request_id = incoming_id if incoming_id else uuid.uuid4().hex[:8]

        # ── 存入 contextvar（自动传播到 structlog contextvars）────────────
        token = _request_id_ctx.set(request_id)
        request.state.request_id = request_id

        # ── trace_id / tenant_id 强制注入 ─────────────────────────────────
        # trace_id 缺失时退化为 request_id，保证每条日志必有追踪键；
        # tenant_id 预留多租户接入点（当前单租户默认 "default"）。
        trace_id = _extract_trace_id(request) or request_id
        tenant_id = request.headers.get("X-Tenant-ID") or "default"
        trace_token = _trace_id_ctx.set(trace_id)
        tenant_token = _tenant_id_ctx.set(tenant_id)
        request.state.trace_id = trace_id
        request.state.tenant_id = tenant_id

        try:
            # structlog contextvars 绑定（此后所有日志强制携带三键）
            try:
                import structlog

                structlog.contextvars.bind_contextvars(request_id=request_id, trace_id=trace_id, tenant_id=tenant_id)
            except ImportError:
                pass

            response = await call_next(request)

            # 响应头返回 request_id
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Trace-ID"] = trace_id
            return response
        finally:
            _request_id_ctx.reset(token)
            _trace_id_ctx.reset(trace_token)
            _tenant_id_ctx.reset(tenant_token)
            try:
                import structlog

                structlog.contextvars.unbind_contextvars("request_id", "trace_id", "tenant_id")
            except ImportError:
                pass
