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

        try:
            # structlog contextvars 绑定
            try:
                import structlog

                structlog.contextvars.bind_contextvars(request_id=request_id)
            except ImportError:
                pass

            response = await call_next(request)

            # 响应头返回 request_id
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            _request_id_ctx.reset(token)
            try:
                import structlog

                structlog.contextvars.unbind_contextvars("request_id")
            except ImportError:
                pass
