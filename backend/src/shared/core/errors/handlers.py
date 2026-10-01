"""
FastAPI 全局异常处理器 — 统一异常处理入口

注册到 FastAPI 应用，自动捕获异常并返回结构化 ErrorResponse。

注册方式（在 app_factory.py 中）：
    from backend.src.shared.core.errors.handlers import register_error_handlers
    register_error_handlers(app)

异常处理策略：
    AppException (旧 exceptions.py) → ErrorResponse（向后兼容）
    BizError (新 errors/exceptions.py) → ErrorResponse(code, message, detail, request_id)
    HTTPException → ErrorResponse（保持 FastAPI 兼容）
    RequestValidationError → ErrorResponse(VALIDATION_ERROR)
    PydanticValidationError → ErrorResponse(INTERNAL_ERROR)
    CircuitOpenError → ErrorResponse(SERVICE_UNAVAILABLE)
    Exception → ErrorResponse(INTERNAL_ERROR)（不泄露内部错误）

注意：此模块统一了旧 exceptions.py 和新 errors/ 的异常处理，
      app_factory.py 只需调用 register_error_handlers() 一次。
"""

import logging
import uuid
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError as PydanticValidationError

from backend.src.shared.core.errors.codes import ErrorCode
from backend.src.shared.core.errors.exceptions import BizError, ErrorResponse

logger = logging.getLogger(__name__)


def _get_request_id(request: Request) -> str:
    """从请求中获取 request_id；若链路未注入，则就地生成一个，保证信封永远可排障。

    契约要求响应信封携带非空 request_id（前端/日志据此关联单次请求），
    因此即使入口缺少 request-id 中间件也必须兜底，而非返回空串。
    """
    rid = getattr(request.state, "request_id", "") or ""
    if not rid:
        rid = uuid.uuid4().hex
        try:
            request.state.request_id = rid
        except Exception:  # pragma: no cover - 极端情况下 state 不可写
            pass
    return rid


def _build_response(request_id: str, code: str, message: str, status_code: int, detail: Any = None) -> JSONResponse:
    """构建统一的 JSON 错误响应。"""
    return JSONResponse(
        status_code=status_code,
        content=ErrorResponse(
            code=code,
            message=message,
            detail=detail,
            request_id=request_id,
        ).model_dump(mode="json"),
    )


def register_error_handlers(app: FastAPI) -> None:
    """注册全局异常处理器（追加到现有处理器之后，不替换）。"""

    @app.exception_handler(BizError)
    async def biz_error_handler(request: Request, exc: BizError) -> JSONResponse:
        """业务异常处理器。"""
        request_id = _get_request_id(request)
        logger.warning(
            f"[BizError] {exc.code}: {exc.message} | {request.method} {request.url.path} | request_id={request_id}"
        )
        return _build_response(
            request_id=request_id,
            code=exc.code,
            message=exc.message,
            status_code=exc.status_code,
            detail=exc.detail,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        """请求体验证异常处理器。"""
        request_id = _get_request_id(request)
        errors = exc.errors()
        detail = [{"field": ".".join(str(loc) for loc in e["loc"]), "message": e["msg"]} for e in errors]

        logger.warning(
            f"[ValidationError] {request.method} {request.url.path} | errors={len(errors)} | request_id={request_id}"
        )
        for e in errors:
            logger.warning(f"  → {'.'.join(str(loc) for loc in e['loc'])}: {e['msg']} (input={e.get('input', 'N/A')})")

        return _build_response(
            request_id=request_id,
            code=ErrorCode.VALIDATION_ERROR,
            message="请求参数验证失败",
            status_code=422,
            detail=detail,
        )

    @app.exception_handler(PydanticValidationError)
    async def pydantic_validation_handler(request: Request, exc: PydanticValidationError) -> JSONResponse:
        """Pydantic 验证异常处理器（Response Model 验证失败）。"""
        request_id = _get_request_id(request)
        logger.warning(f"[PydanticValidationError] {request.method} {request.url.path} | request_id={request_id}")
        return _build_response(
            request_id=request_id,
            code=ErrorCode.INTERNAL_ERROR,
            message="数据格式错误",
            status_code=500,
            detail=str(exc),
        )

    # CircuitOpenError（如果存在）
    try:
        from backend.src.shared.core.circuit_breaker import CircuitOpenError

        @app.exception_handler(CircuitOpenError)
        async def circuit_open_handler(request: Request, exc: CircuitOpenError) -> JSONResponse:
            """熔断器开启异常处理器。"""
            request_id = _get_request_id(request)
            logger.warning(
                f"[CircuitOpen] {exc.circuit_name} | {request.method} {request.url.path} | request_id={request_id}"
            )
            return _build_response(
                request_id=request_id,
                code=ErrorCode.DATA_SOURCE_UNAVAILABLE,
                message=f"服务暂时不可用（{exc.circuit_name} 熔断中），请稍后重试",
                status_code=503,
            )
    except ImportError:
        pass

    # AppException（旧 exceptions.py 的业务异常类，向后兼容）
    try:
        from backend.src.shared.core.exceptions import AppException

        @app.exception_handler(AppException)
        async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
            """旧版 AppException 处理器（向后兼容，迁移到 BizError 后可移除）。"""
            request_id = _get_request_id(request)
            logger.warning(
                f"[AppException] code={exc.code}, message={exc.message}, "
                f"path={request.url.path}, request_id={request_id}"
            )
            return _build_response(
                request_id=request_id,
                code=exc.code,
                message=exc.message,
                status_code=exc.status_code,
                detail=exc.details,
            )
    except ImportError:
        pass

    # HTTPException（FastAPI 内置异常，由旧 exceptions.py 处理，现合并到此）
    try:
        from fastapi import HTTPException

        @app.exception_handler(HTTPException)
        async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
            """FastAPI HTTPException 处理器。"""
            request_id = _get_request_id(request)
            logger.warning(f"[HTTPException] status={exc.status_code}, detail={exc.detail}, path={request.url.path}")
            return _build_response(
                request_id=request_id,
                code=f"HTTP_{exc.status_code}",
                message=str(exc.detail) if exc.detail else "请求失败",
                status_code=exc.status_code,
            )
    except ImportError:
        pass

    # 通用兜底（所有未捕获的异常）
    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """未处理异常兜底（不泄露内部错误信息）。"""
        request_id = _get_request_id(request)

        # BizError / AppException / HTTPException 已被上面的处理器捕获，不应到达这里
        if isinstance(exc, BizError):
            return _build_response(
                request_id=request_id,
                code=exc.code,
                message=exc.message,
                status_code=exc.status_code,
            )

        # 兼容旧 AppException 直接到达兜底的情况
        try:
            from backend.src.shared.core.exceptions import AppException

            if isinstance(exc, AppException):
                return _build_response(
                    request_id=request_id,
                    code=exc.code,
                    message=exc.message,
                    status_code=exc.status_code,
                    detail=exc.details,
                )
        except ImportError:
            pass

        logger.error(
            f"[UnhandledError] {type(exc).__name__}: {exc} | "
            f"{request.method} {request.url.path} | request_id={request_id}",
            exc_info=True,
        )

        return _build_response(
            request_id=request_id,
            code=ErrorCode.INTERNAL_ERROR,
            message="内部服务错误，请稍后重试",
            status_code=500,
            detail=None,  # 不泄露内部错误
        )

    logger.info("[ErrorHandlers] 全局异常处理器已注册")
