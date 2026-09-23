"""
请求追踪中间件模块

为每个 HTTP 请求注入唯一的 X-Request-ID，并通过 structlog contextvars
在整个请求链路中自动携带 request_id，实现端到端追踪。

用法（在 app_factory.py 中）：
    from backend.src.shared.core.middleware import RequestIdMiddleware
    app.add_middleware(RequestIdMiddleware)

在其他模块中获取当前请求 ID：
    from backend.src.shared.core.middleware.request_id import get_request_id
    request_id = get_request_id()  # 返回当前请求的 request_id
"""
