"""
统一异常处理模块
提供业务异常类和全局异常处理器

使用方式：
    from backend.src.shared.core.exceptions import AppException, ValidationError, NotFoundError

    # 在路由中使用
    raise NotFoundError("资源不存在", code="RESOURCE_NOT_FOUND")

    # 或使用通用 AppException
    raise AppException(code="CUSTOM_CODE", message="自定义错误", status_code=400)
"""

import logging
import traceback
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

logger = logging.getLogger(__name__)


# ── 异常响应模型 ────────────────────────────────────────────────────────────────


class ErrorResponse(BaseModel):
    """统一错误响应格式"""

    code: str = "UNKNOWN_ERROR"
    message: str = "未知错误"
    request_id: str | None = None


class ErrorDetail(BaseModel):
    """详细错误信息（仅开发环境）"""

    code: str
    message: str
    detail: str | None = None
    request_id: str | None = None


# ── 业务异常类 ─────────────────────────────────────────────────────────────────


class AppException(Exception):
    """
    基础业务异常类

    Attributes:
        code: 错误代码，用于前端识别错误类型
        message: 用户友好的错误信息
        status_code: HTTP 状态码
        details: 详细信息（仅内部使用，不返回给客户端）
    """

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: Any = None,
    ):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details

    def to_response(self, request_id: str | None = None) -> dict[str, Any]:
        """转换为 API 响应格式"""
        return {
            "code": self.code,
            "message": self.message,
            "request_id": request_id,
        }


# ── 预定义异常类 ───────────────────────────────────────────────────────────────


class ValidationError(AppException):
    """参数校验错误"""

    def __init__(self, message: str = "参数校验失败", code: str = "VALIDATION_ERROR"):
        super().__init__(code=code, message=message, status_code=422)


class NotFoundError(AppException):
    """资源不存在"""

    def __init__(self, message: str = "资源不存在", code: str = "NOT_FOUND"):
        super().__init__(code=code, message=message, status_code=404)


class UnauthorizedError(AppException):
    """未授权"""

    def __init__(self, message: str = "未授权访问", code: str = "UNAUTHORIZED"):
        super().__init__(code=code, message=message, status_code=401)


class ForbiddenError(AppException):
    """禁止访问"""

    def __init__(self, message: str = "禁止访问", code: str = "FORBIDDEN"):
        super().__init__(code=code, message=message, status_code=403)


class ConflictError(AppException):
    """资源冲突"""

    def __init__(self, message: str = "资源冲突", code: str = "CONFLICT"):
        super().__init__(code=code, message=message, status_code=409)


class InternalServerError(AppException):
    """服务器内部错误"""

    def __init__(self, message: str = "服务器内部错误", code: str = "INTERNAL_ERROR"):
        super().__init__(code=code, message=message, status_code=500)


# ── 全局异常处理器 ──────────────────────────────────────────────────────────────


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    """
    处理 AppException 及其子类的全局异常处理器

    将业务异常转换为统一格式的 JSON 响应。
    """
    request_id = request.headers.get("X-Request-ID")

    # 记录日志
    logger.warning(
        f"[AppException] code={exc.code}, message={exc.message}, path={request.url.path}, request_id={request_id}"
    )

    return JSONResponse(
        status_code=exc.status_code,
        content=exc.to_response(request_id),
    )


async def http_exception_handler(request: Request, exc) -> JSONResponse:
    """
    处理 FastAPI HTTPException 的全局异常处理器

    将 FastAPI 内置 HTTPException 转换为统一格式。
    """
    request_id = request.headers.get("X-Request-ID")

    # 记录日志
    logger.warning(f"[HTTPException] status={exc.status_code}, detail={exc.detail}, path={request.url.path}")

    # 将 detail 字符串转为标准格式
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": f"HTTP_{exc.status_code}",
            "message": str(exc.detail) if exc.detail else "请求失败",
            "request_id": request_id,
        },
    )


async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    处理所有未捕获异常的全局异常处理器

    确保敏感信息不泄露到客户端，同时记录完整错误日志。
    """
    request_id = request.headers.get("X-Request-ID")

    # 记录完整错误信息到日志
    logger.error(
        f"[UnhandledException] type={type(exc).__name__}, "
        f"message={str(exc)}, path={request.url.path}, "
        f"request_id={request_id}\n{traceback.format_exc()}"
    )

    # 响应中不泄露具体错误信息
    return JSONResponse(
        status_code=500,
        content={
            "code": "INTERNAL_ERROR",
            "message": "服务器内部错误，请稍后重试",
            "request_id": request_id,
        },
    )


# ── 异常处理器注册表 ───────────────────────────────────────────────────────────


def register_exception_handlers(app) -> None:
    """
    注册所有异常处理器到 FastAPI 应用

    Args:
        app: FastAPI 应用实例
    """
    from fastapi import HTTPException

    # 注册业务异常处理器
    app.add_exception_handler(AppException, app_exception_handler)

    # 注册 FastAPI 内置 HTTPException 处理器
    app.add_exception_handler(HTTPException, http_exception_handler)

    # 注册通用异常处理器（兜底）
    app.add_exception_handler(Exception, generic_exception_handler)

    logger.info("[Exceptions] Registered global exception handlers")
