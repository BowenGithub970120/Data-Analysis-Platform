"""
安全响应头中间件

为所有 HTTP 响应添加安全相关的 HTTP 头：
- X-Content-Type-Options: nosniff — 防止 MIME 嗅探
- X-Frame-Options: DENY — 防止点击劫持
- X-XSS-Protection: 0 — 禁用旧版浏览器 XSS 过滤器（现代方案依赖 CSP）
- Referrer-Policy: strict-origin-when-cross-origin — 限制 Referrer 泄露
- Content-Security-Policy — 限制资源加载来源（开发环境宽松，生产环境严格）
- Permissions-Policy — 禁用不需要的浏览器 API
"""

import logging

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)

# ── 预计算 CSP 字符串（模块加载时一次性计算，避免每请求拼接）──
_PROD_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob: https:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)
_DEV_CSP = (
    "default-src 'self' 'unsafe-inline' 'unsafe-eval'; "
    "img-src 'self' data: blob: https: http://localhost:*; "
    "connect-src 'self' http://localhost:* ws://localhost:* wss://localhost:*; "
    "frame-ancestors 'none'"
)
_HSTS = "max-age=31536000; includeSubDomains"
_PERMISSIONS_POLICY = "camera=(), microphone=(), geolocation=()"
_STATIC_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "X-XSS-Protection": "0",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": _PERMISSIONS_POLICY,
}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """为所有响应添加安全头。"""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)

        # 批量写入静态安全头
        response.headers.update(_STATIC_HEADERS)

        # 生产环境 HSTS
        if settings.IS_PRODUCTION:
            response.headers["Strict-Transport-Security"] = _HSTS

        # CSP：使用预计算字符串，避免每次请求拼接
        response.headers["Content-Security-Policy"] = _PROD_CSP if settings.IS_PRODUCTION else _DEV_CSP

        return response
