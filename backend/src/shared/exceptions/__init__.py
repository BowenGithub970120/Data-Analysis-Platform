"""共享异常定义"""

from .base import (
    AppException,
    BusinessException,
    InfrastructureException,
    NotFoundException,
    ValidationException,
)

__all__ = [
    "AppException",
    "NotFoundException",
    "ValidationException",
    "BusinessException",
    "InfrastructureException",
]
