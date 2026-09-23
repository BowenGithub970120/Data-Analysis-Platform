"""
统一响应格式模块（吸收 Go Server 精华）

提供 Google API 风格的统一响应格式，支持：
- code: 业务状态码（数字）
- status: HTTP 状态描述
- message: 用户友好的消息
- data: 响应数据
- trace_id: 请求追踪ID
- timestamp: Unix 时间戳
- total: 分页总数（可选）

使用方式：
    from backend.src.shared.core.responses import ApiResponse, ApiListResponse, success, error

    # 简单响应
    return success(data={"user": {"id": 1, "name": "张三"}})

    # 列表响应（带分页）
    return ApiListResponse(
        data=users,
        total=100,
        message="获取成功"
    )

    # 错误响应
    return error(code=404, message="资源不存在")
"""

import time
import uuid
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, TypeVar

T = TypeVar("T")


class ResponseStatus(str, Enum):
    """响应状态枚举"""

    OK = "OK"
    CREATED = "CREATED"
    BAD_REQUEST = "BAD_REQUEST"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    RATE_LIMITED = "RATE_LIMITED"


@dataclass
class ApiResponse:
    """
    统一 API 响应格式（Google API 风格）

    Attributes:
        code: 业务状态码（数字），200=成功，4xx=客户端错误，5xx=服务端错误
        status: HTTP 状态描述
        message: 用户友好的消息
        data: 响应数据
        trace_id: 请求追踪ID（用于日志关联）
        timestamp: Unix 时间戳
    """

    code: int = 200
    status: str = ResponseStatus.OK.value
    message: str = "请求成功"
    data: Any = None
    trace_id: str | None = None
    timestamp: int = field(default_factory=lambda: int(time.time()))

    def __post_init__(self):
        """初始化时自动生成 trace_id"""
        if self.trace_id is None:
            self.trace_id = str(uuid.uuid4())[:16]

    def to_dict(self) -> dict[str, Any]:
        """转换为字典，移除 None 值"""
        result = asdict(self)
        return {k: v for k, v in result.items() if v is not None}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ApiResponse":
        """从字典创建响应"""
        return cls(**{k: v for k, v in data.items() if k in cls.__annotations__})


@dataclass
class ApiListResponse(ApiResponse):
    """
    列表响应格式（支持分页）

    在 ApiResponse 基础上增加了 total 字段用于分页场景。
    """

    data: list[Any] = field(default_factory=list)
    total: int = 0

    def __post_init__(self):
        super().__post_init__()
        if self.status == ResponseStatus.OK.value:
            self.status = "OK"


@dataclass
class ApiCreatedResponse(ApiResponse):
    """
    创建成功响应格式

    用于 POST 请求成功创建资源的场景。
    """

    code: int = 201
    status: str = ResponseStatus.CREATED.value
    message: str = "创建成功"

    def __post_init__(self):
        super().__post_init__()


# ── 便捷工厂函数 ────────────────────────────────────────────────────────────────


def success(
    data: Any = None,
    message: str = "请求成功",
    code: int = 200,
    trace_id: str | None = None,
) -> dict[str, Any]:
    """
    创建成功响应

    Args:
        data: 响应数据
        message: 成功消息
        code: 状态码，默认 200
        trace_id: 请求追踪ID

    Returns:
        dict: 统一响应字典

    Example:
        return success(data={"id": 1}, message="用户创建成功")
    """
    return ApiResponse(
        code=code,
        status=ResponseStatus.OK.value,
        message=message,
        data=data,
        trace_id=trace_id,
    ).to_dict()


def created(
    data: Any = None,
    message: str = "创建成功",
    trace_id: str | None = None,
) -> dict[str, Any]:
    """
    创建成功响应（201）

    Args:
        data: 创建的资源数据
        message: 成功消息
        trace_id: 请求追踪ID

    Returns:
        dict: 统一响应字典
    """
    return ApiCreatedResponse(
        message=message,
        data=data,
        trace_id=trace_id,
    ).to_dict()


def list_response(
    data: list[Any],
    total: int,
    message: str = "获取成功",
    trace_id: str | None = None,
) -> dict[str, Any]:
    """
    列表响应（支持分页）

    Args:
        data: 数据列表
        total: 总数（用于分页）
        message: 成功消息
        trace_id: 请求追踪ID

    Returns:
        dict: 统一响应字典

    Example:
        return list_response(data=users, total=100, message="获取用户列表成功")
    """
    return ApiListResponse(
        data=data,
        total=total,
        message=message,
        trace_id=trace_id,
    ).to_dict()


def error(
    code: int = 500,
    message: str = "服务器内部错误",
    status: str | None = None,
    trace_id: str | None = None,
) -> dict[str, Any]:
    """
    错误响应

    Args:
        code: 错误状态码
        message: 错误消息
        status: HTTP 状态描述，默认根据 code 自动推断
        trace_id: 请求追踪ID

    Returns:
        dict: 统一响应字典

    Example:
        return error(code=404, message="资源不存在")
    """
    if status is None:
        status_map = {
            400: ResponseStatus.BAD_REQUEST.value,
            401: ResponseStatus.UNAUTHORIZED.value,
            403: ResponseStatus.FORBIDDEN.value,
            404: ResponseStatus.NOT_FOUND.value,
            429: ResponseStatus.RATE_LIMITED.value,
            500: ResponseStatus.INTERNAL_ERROR.value,
        }
        status = status_map.get(code, ResponseStatus.INTERNAL_ERROR.value)

    return ApiResponse(
        code=code,
        status=status,
        message=message,
        trace_id=trace_id,
    ).to_dict()


def bad_request(
    message: str = "请求参数错误",
    trace_id: str | None = None,
) -> dict[str, Any]:
    """400 错误响应"""
    return error(code=400, message=message, status=ResponseStatus.BAD_REQUEST.value, trace_id=trace_id)


def unauthorized(
    message: str = "未授权访问",
    trace_id: str | None = None,
) -> dict[str, Any]:
    """401 错误响应"""
    return error(code=401, message=message, status=ResponseStatus.UNAUTHORIZED.value, trace_id=trace_id)


def forbidden(
    message: str = "禁止访问",
    trace_id: str | None = None,
) -> dict[str, Any]:
    """403 错误响应"""
    return error(code=403, message=message, status=ResponseStatus.FORBIDDEN.value, trace_id=trace_id)


def not_found(
    message: str = "资源不存在",
    trace_id: str | None = None,
) -> dict[str, Any]:
    """404 错误响应"""
    return error(code=404, message=message, status=ResponseStatus.NOT_FOUND.value, trace_id=trace_id)


def rate_limited(
    message: str = "请求过于频繁，请稍后再试",
    trace_id: str | None = None,
) -> dict[str, Any]:
    """429 错误响应"""
    return error(code=429, message=message, status=ResponseStatus.RATE_LIMITED.value, trace_id=trace_id)


# ── FastAPI / Pydantic 响应模型 ────────────────────────────────────────────────


from pydantic import BaseModel, Field


class APIResponse(BaseModel):
    """统一成功响应 Pydantic 模型

    用于 FastAPI response_model 声明，提供 OpenAPI 文档生成。
    与 dataclass ApiResponse 的 dict 输出保持字段对齐。

    Fields:
        code: 业务状态码，200=成功
        data: 响应数据（泛型，由调用方指定具体类型）
        message: 用户友好的消息
        trace_id: 请求追踪 ID
        timestamp: Unix 时间戳
    """

    code: int = Field(default=200, description="业务状态码")
    data: object | None = Field(default=None, description="响应数据")
    message: str = Field(default="请求成功", description="用户友好的消息")
    trace_id: str | None = Field(default=None, description="请求追踪 ID")
    timestamp: int | None = Field(default=None, description="Unix 时间戳")

    model_config = {"extra": "allow"}  # 允许额外字段，兼容 success 等旧字段


class APIErrorResponse(BaseModel):
    """统一错误响应 Pydantic 模型

    与 error() / bad_request() / not_found() 等工厂函数的 dict 输出对齐。
    额外保留 success=False 字段用于向后兼容。

    Fields:
        code: 业务错误码
        message: 错误描述
        detail: 详细错误信息（可选）
        trace_id: 请求追踪 ID
        timestamp: Unix 时间戳
    """

    code: int = Field(default=500, description="业务错误码")
    message: str = Field(default="服务器内部错误", description="错误描述")
    detail: str | None = Field(default=None, description="详细错误信息")
    trace_id: str | None = Field(default=None, description="请求追踪 ID")
    timestamp: int | None = Field(default=None, description="Unix 时间戳")

    model_config = {"extra": "allow"}  # 允许额外字段，兼容 success/error 等旧字段


def get_response_model(data_model: type):
    """
    获取 Pydantic 响应模型（用于 FastAPI 路由）

    Args:
        data_model: 数据模型类

    Returns:
        type: Pydantic 模型类

    Example:
        @router.get("/users", response_model=get_response_model(list[UserSchema]))
        async def list_users():
            ...
    """
    from pydantic import BaseModel, ConfigDict

    class ResponseModel(BaseModel):
        code: int = 200
        status: str = "OK"
        message: str = "请求成功"
        data: data_model = None
        trace_id: str | None = None
        timestamp: int = None

        model_config = ConfigDict(
            json_schema_extra={
                "example": {
                    "code": 200,
                    "status": "OK",
                    "message": "请求成功",
                    "data": {},
                    "trace_id": "abc123",
                    "timestamp": 1716057600,
                }
            }
        )

    return ResponseModel
