"""
FastAPI 应用工厂模块
统一创建和配置 FastAPI 应用实例
"""

import logging
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.src.bootstrap.lifespan import lifespan
from backend.src.bootstrap.router_registry import register_routers
from backend.src.shared.core.config import settings
from backend.src.shared.core.paths import BACKEND_DIR, PROJECT_ROOT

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
    from backend.src.shared.core.auth import AuthMiddleware
    from backend.src.shared.core.logging_middleware import LoggingMiddleware

    # 生产环境禁用 API 文档（/docs, /redoc, /openapi.json），防止接口暴露
    _api_doc_kwargs = {"docs_url": None, "redoc_url": None, "openapi_url": None} if settings.IS_PRODUCTION else {}

    # 创建应用实例
    # default_response_class 使用 SafeJSONResponse，自动将 inf/nan 替换为 null
    from backend.src.shared.core.safe_json import SafeJSONResponse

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
        from backend.src.shared.core.errors.handlers import register_error_handlers

        register_error_handlers(app)
    except Exception as e:
        logger.warning(f"[ErrorHandlers] 业务异常处理器注册失败: {e}")

    # ── 中间件配置 ──────────────────────────────────────────────────────────
    # 注意：后注册先执行，顺序与注册顺序相反

    # Prometheus 指标中间件已由 RequestTimingMiddleware 统一覆盖（app_ 前缀指标），
    # 旧的 metrics_middleware（http_ 前缀指标）不再注册以避免语义重复。
    # 如需 http_ 前缀指标兼容旧 Grafana 面板，请临时取消下方注释并同步更新 alert_rules.yml。
    # try:
    #     from backend.src.shared.core.metrics import metrics_middleware
    #     app.middleware("http")(metrics_middleware)
    # except ImportError:
    #     pass

    # 幂等中间件（X-Idempotency-Key 去重，系统设计 §3.5.2）
    # 注意：后注册先执行 —— 注册在 AuthMiddleware 之前，使其在鉴权「之后」执行，
    # 构建 idempotency key 时可读取 request.state.user_id；无 key 请求零开销透传
    from backend.src.shared.core.middleware.idempotency import IdempotencyMiddleware

    app.add_middleware(IdempotencyMiddleware)

    # 全局鉴权中间件
    app.add_middleware(AuthMiddleware)

    # 安全响应头中间件（X-Content-Type-Options, X-Frame-Options, HSTS, CSP 等）
    from backend.src.shared.core.middleware.security_headers import SecurityHeadersMiddleware

    app.add_middleware(SecurityHeadersMiddleware)

    # 全局 IP 限流中间件（令牌桶：100 req/s，突发 200）
    # REDIS_URL 配置后自动切换为 Redis 分布式限流（跨 Worker 共享）
    from backend.src.shared.core.middleware.rate_limit import RateLimitMiddleware, _global_limiter

    app.add_middleware(RateLimitMiddleware, limiter=_global_limiter)

    # 请求追踪中间件（注入 X-Request-ID + structlog contextvars）
    from backend.src.shared.core.middleware.request_id import RequestIdMiddleware

    app.add_middleware(RequestIdMiddleware)

    # 写方法审计兜底中间件（POST/PUT/DELETE/PATCH 全量留痕 → logs/audit.log）
    # 注册在 Auth/RequestId 之后：响应阶段写入时 state.user_id / state.request_id 已就绪
    # AUDIT_WRITE_MIDDLEWARE=0 可关闭
    from backend.src.shared.core.middleware.audit_write import AuditWriteMiddleware

    app.add_middleware(AuditWriteMiddleware)

    # 请求计时中间件（Prometheus metrics 导出）
    from backend.src.shared.core.middleware.timing import RequestTimingMiddleware

    app.add_middleware(RequestTimingMiddleware)

    # 日志中间件（最内层）
    app.add_middleware(LoggingMiddleware, enable_logging=True)

    # CORS（真正最外层：后注册先执行，确保 401/429 等中间件短路响应也带 CORS 头）
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"] if settings.IS_PRODUCTION else ["*"],
        allow_headers=["Authorization", "Content-Type", "Accept", "Origin", "X-Requested-With"]
        if settings.IS_PRODUCTION
        else ["*"],
    )

    # ── 路由注册 ───────────────────────────────────────────────────────────
    register_routers(app)

    # ── 前端静态文件（生产模式）─────────────────────────────────────────────
    # 前端产物路径：FRONTEND_DIST 显式配置 > backend/dist（历史部署布局）
    # > 仓库根 dist（Vite 默认 outDir，见 .env 的 VITE_OUT_DIR）。
    # 路径锚点统一从 paths.py 取，禁止在此用 __file__ 推算（architecture_gate）。
    _env_dist = os.environ.get("FRONTEND_DIST", "")
    _configured = Path(_env_dist).expanduser() if _env_dist else None
    if _configured is not None and not _configured.is_absolute():
        _configured = PROJECT_ROOT / _configured
    _frontend_candidates = [d for d in (_configured, BACKEND_DIR / "dist", PROJECT_ROOT / "dist") if d is not None]
    _FRONTEND_DIST = next((d for d in _frontend_candidates if (d / "index.html").exists()), None)
    if _FRONTEND_DIST is not None:
        _index_file = _FRONTEND_DIST / "index.html"
        # 挂载 dist/assets 等静态资源
        assets_dir = _FRONTEND_DIST / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend_assets")
        icons_dir = _FRONTEND_DIST / "icons"
        if icons_dir.is_dir():
            app.mount("/icons", StaticFiles(directory=str(icons_dir)), name="frontend_icons")

        # favicon
        @app.get("/favicon.ico", include_in_schema=False)
        async def _favicon():
            return FileResponse(str(_FRONTEND_DIST / "favicon.ico"))

        # SPA fallback 中间件（在所有路由匹配失败后兜底）
        @app.middleware("http")
        async def _spa_middleware(request, call_next):
            from starlette.responses import Response as StarletteResponse

            response = await call_next(request)
            # 只对 404 且非 API 路径做 SPA fallback
            if response.status_code == 404 and not request.url.path.startswith("/api/"):
                # 排除静态资源路径
                if not any(request.url.path.startswith(p) for p in ("/assets/", "/icons/", "/favicon.ico")):
                    html = _index_file.read_text(encoding="utf-8")
                    return StarletteResponse(html, media_type="text/html", status_code=200)
            return response

        logger.info("[AppFactory] 前端静态文件已挂载 (SPA fallback): %s", _FRONTEND_DIST)
    else:
        logger.info(
            "[AppFactory] 未找到前端构建产物（已检查: %s），跳过静态文件挂载；可用 FRONTEND_DIST 指定路径",
            ", ".join(str(d) for d in _frontend_candidates),
        )

    return app
