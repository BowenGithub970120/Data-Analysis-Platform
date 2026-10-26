"""
交易域错误类型（ADR-056 决策 5：失败语义必须可判）
==================================================

下单链路此前把一切失败都压成 ``{"code": 1, "message": ...}`` 并返回 **HTTP 200**，
前端只看状态码就会把"下单失败"当成"下单成功"。本模块用**异常类型**表达失败语义，
由 API 层（exchange_router）映射为 4xx/5xx。

领域层不依赖 FastAPI：这里只定义业务异常，HTTP 映射在 api 层完成。
"""

from __future__ import annotations


class TradingError(RuntimeError):
    """交易域错误基类（带机器可读 code）。"""

    code = "trading_error"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class OrderRequestError(TradingError):
    """请求本身不合法（缺字段、类型错误）→ HTTP 400"""

    code = "invalid_request"


class AccountNotFoundError(TradingError):
    """账户不存在或不属于当前用户 → HTTP 404"""

    code = "account_not_found"


class OrderRejectedError(TradingError):
    """下单被守门/风控拒绝（幂等键缺失、实盘未确认、超限额、规则拦截）→ HTTP 403"""

    code = "order_rejected"


class ExchangeExecutionError(TradingError):
    """交易所侧执行失败（网络、签名、余额不足、交易所拒单）→ HTTP 502"""

    code = "exchange_execution_failed"
