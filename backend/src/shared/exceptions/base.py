"""共享异常基类"""

from typing import Any


class AppException(Exception):
    """
    应用异常基类

    所有业务异常的父类，支持错误码和额外数据。
    """

    def __init__(self, message: str, code: str = "APP_ERROR", details: dict[str, Any] | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "code": self.code,
            "message": self.message,
            "details": self.details,
        }

    def __str__(self) -> str:
        return f"[{self.code}] {self.message}"


class NotFoundException(AppException):
    """资源不存在异常"""

    def __init__(self, resource: str, identifier: Any, message: str | None = None):
        msg = message or f"{resource} not found: {identifier}"
        super().__init__(message=msg, code="NOT_FOUND", details={"resource": resource, "identifier": str(identifier)})


class ValidationException(AppException):
    """数据验证异常"""

    def __init__(self, message: str, field: str | None = None, value: Any | None = None):
        details = {}
        if field:
            details["field"] = field
        if value is not None:
            details["value"] = str(value)
        super().__init__(message=message, code="VALIDATION_ERROR", details=details)


class BusinessException(AppException):
    """业务逻辑异常"""

    def __init__(self, message: str, business_code: str | None = None):
        super().__init__(message=message, code=business_code or "BUSINESS_ERROR")


class InfrastructureException(AppException):
    """基础设施异常（数据库、网络等）"""

    def __init__(self, message: str, cause: Exception | None = None):
        details = {}
        if cause:
            details["cause"] = str(cause)
        super().__init__(message=message, code="INFRASTRUCTURE_ERROR", details=details)


# 量化交易特定异常
class QuantException(AppException):
    """量化交易异常基类"""

    def __init__(self, message: str, strategy_id: int | None = None, stock_code: str | None = None):
        details = {}
        if strategy_id:
            details["strategy_id"] = strategy_id
        if stock_code:
            details["stock_code"] = stock_code
        super().__init__(message=message, code="QUANT_ERROR", details=details)


class BacktestException(QuantException):
    """回测异常"""

    def __init__(self, message: str, strategy_id: int | None = None):
        super().__init__(message=message, strategy_id=strategy_id)
        self.code = "BACKTEST_ERROR"


class DataException(QuantException):
    """数据异常"""

    def __init__(self, message: str, stock_code: str | None = None):
        super().__init__(message=message, stock_code=stock_code)
        self.code = "DATA_ERROR"


class RiskException(QuantException):
    """风控异常"""

    def __init__(self, message: str, risk_level: str | None = None):
        details = {}
        if risk_level:
            details["risk_level"] = risk_level
        super().__init__(message=message, code="RISK_ERROR", details=details)
