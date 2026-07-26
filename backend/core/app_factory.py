"""
FastAPI 应用工厂模块
统一创建和配置 FastAPI 应用实例
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.core.config import settings
from backend.core.lifespan import lifespan
from backend.core.router_registry import register_routers

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """
    创建并配置 FastAPI 应用实例

    配置内容：
    - CORS 中间件
    - 鉴权中间件
    - 日志中间件
    - 全局异常处理器
    - 所有业务路由

    Returns:
        配置完成的 FastAPI 应用实例
    """
    # 导入中间件和异常处理器（在函数内部延迟导入，避免循环依赖）
    from backend.core.auth import AuthMiddleware
    from backend.core.logging_middleware import LoggingMiddleware

    # 生产环境禁用 API 文档（/docs, /redoc, /openapi.json），防止接口暴露
    _api_doc_kwargs = {"docs_url": None, "redoc_url": None, "openapi_url": None} if settings.IS_PRODUCTION else {}

    # 创建应用实例
    # default_response_class 使用 SafeJSONResponse，自动将 inf/nan 替换为 null
    from backend.core.safe_json import SafeJSONResponse

    app = FastAPI(
        title="统一后端 API",
        description="ART 量化分析系统后端 API",
        version="3.0.1",
        default_response_class=SafeJSONResponse,
        lifespan=lifespan,
        **_api_doc_kwargs,
    )

    # ── 异常处理器注册（统一入口：errors/handlers.py）────────────────────
    # 包含：AppException, BizError, HTTPException, RequestValidationError,
    #       PydanticValidationError, CircuitOpenError, Exception（兜底）
    try:
        from backend.core.errors.handlers import register_error_handlers

        register_error_handlers(app)
    except Exception as e:
        logger.warning(f"[ErrorHandlers] 业务异常处理器注册失败: {e}")

    # ── 中间件配置 ──────────────────────────────────────────────────────────
    # 注意：后注册先执行，顺序与注册顺序相反

    # Prometheus 指标中间件已由 RequestTimingMiddleware 统一覆盖（app_ 前缀指标），
    # 旧的 metrics_middleware（http_ 前缀指标）不再注册以避免语义重复。
    # 如需 http_ 前缀指标兼容旧 Grafana 面板，请临时取消下方注释并同步更新 alert_rules.yml。
    # try:
    #     from backend.core.metrics import metrics_middleware
    #     app.middleware("http")(metrics_middleware)
    # except ImportError:
    #     pass

    # CORS（最外层）
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"] if settings.IS_PRODUCTION else ["*"],
        allow_headers=["Authorization", "Content-Type", "Accept", "Origin", "X-Requested-With"]
        if settings.IS_PRODUCTION
        else ["*"],
    )

    # 全局鉴权中间件
    app.add_middleware(AuthMiddleware)

    # 安全响应头中间件（X-Content-Type-Options, X-Frame-Options, HSTS, CSP 等）
    from backend.core.middleware.security_headers import SecurityHeadersMiddleware

    app.add_middleware(SecurityHeadersMiddleware)

    # 全局 IP 限流中间件（令牌桶：100 req/s，突发 200）
    # REDIS_URL 配置后自动切换为 Redis 分布式限流（跨 Worker 共享）
    from backend.core.middleware.rate_limit import RateLimitMiddleware, _global_limiter

    app.add_middleware(RateLimitMiddleware, limiter=_global_limiter)

    # 请求追踪中间件（注入 X-Request-ID + structlog contextvars）
    from backend.core.middleware.request_id import RequestIdMiddleware

    app.add_middleware(RequestIdMiddleware)

    # 请求计时中间件（Prometheus metrics 导出）
    from backend.core.middleware.timing import RequestTimingMiddleware

    app.add_middleware(RequestTimingMiddleware)

    # 日志中间件（最内层）
    app.add_middleware(LoggingMiddleware, enable_logging=True)

    # ── 路由注册 ───────────────────────────────────────────────────────────
    register_routers(app)

    return app
