"""
业务异常类

定义分层异常体系，与 ErrorCode 配合使用。

异常层次：
    BizError (基类)
    ├── NotFoundError
    ├── PermissionError
    ├── ValidationError
    └── ConflictError
"""

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel

from backend.src.shared.core.errors.codes import ErrorCode, get_error_message

# ── 统一错误响应模型 ──────────────────────────────────────────────────────────


class ErrorResponse(BaseModel):
    """统一错误响应格式（与现有 exceptions.py 的 ErrorResponse 兼容扩展）。"""

    code: str
    message: str
    detail: Any = None
    request_id: str = ""
    timestamp: datetime = None

    def __init__(self, **data: Any) -> None:
        if "timestamp" not in data or data["timestamp"] is None:
            data["timestamp"] = datetime.now(timezone.utc)
        super().__init__(**data)


# ── 异常类 ──────────────────────────────────────────────────────────────────


class BizError(Exception):
    """业务异常基类。

    所有业务错误都应使用此类或其子类，确保错误码和消息结构化。

    Args:
        code: 业务错误码（ErrorCode 枚举值）
        message: 用户可读错误消息（默认从 ErrorCode 映射表获取）
        status_code: HTTP 状态码（默认根据 code 推断）
        detail: 调试详情（仅开发环境返回）
    """

    def __init__(
        self,
        code: str | ErrorCode,
        message: str = "",
        status_code: int | None = None,
        detail: Any = None,
    ) -> None:
        code_str = code.value if isinstance(code, ErrorCode) else code
        self.code: str = code_str

        try:
            error_code = ErrorCode(self.code)
        except ValueError:
            error_code = ErrorCode.INTERNAL_ERROR
        self.message = message or get_error_message(error_code)
        self.detail = detail

        # 根据 code 前缀推断默认 HTTP 状态码
        if status_code is not None:
            self.status_code = status_code
        elif self.code.startswith("2"):
            self.status_code = 400
        elif self.code.startswith("3"):
            self.status_code = 502  # 数据源不可用
        elif self.code.startswith("5"):
            self.status_code = 500
        elif self.code == ErrorCode.NOT_FOUND.value:
            self.status_code = 404
        elif self.code == ErrorCode.PERMISSION_DENIED.value:
            self.status_code = 403
        elif self.code == ErrorCode.AUTH_REQUIRED.value:
            self.status_code = 401
        elif self.code == ErrorCode.VALIDATION_ERROR.value:
            self.status_code = 422
        elif self.code == ErrorCode.CONFLICT.value:
            self.status_code = 409
        elif self.code == ErrorCode.RATE_LIMITED.value:
            self.status_code = 429
        else:
            self.status_code = 500

        super().__init__(self.message)

    def to_response(self, request_id: str = "") -> ErrorResponse:
        """转换为 ErrorResponse（用于异常处理器）。"""
        return ErrorResponse(
            code=self.code,
            message=self.message,
            detail=self.detail,
            request_id=request_id,
        )


class NotFoundError(BizError):
    """资源不存在异常。"""

    def __init__(self, message: str = "资源不存在", detail: Any = None) -> None:
        super().__init__(code=ErrorCode.NOT_FOUND, message=message, status_code=404, detail=detail)


class PermissionError(BizError):
    """权限不足异常。"""

    def __init__(self, message: str = "权限不足", detail: Any = None) -> None:
        super().__init__(code=ErrorCode.PERMISSION_DENIED, message=message, status_code=403, detail=detail)


class ValidationError(BizError):
    """参数验证异常。"""

    def __init__(self, message: str = "参数验证失败", detail: Any = None) -> None:
        super().__init__(code=ErrorCode.VALIDATION_ERROR, message=message, status_code=422, detail=detail)


class ConflictError(BizError):
    """资源冲突异常。"""

    def __init__(self, message: str = "资源冲突", detail: Any = None) -> None:
        super().__init__(code=ErrorCode.CONFLICT, message=message, status_code=409, detail=detail)
