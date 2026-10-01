"""
业务错误码定义

按域分组，编码规则：
- 1xxx: 通用错误
- 2xxx: 量化域（回测/策略/因子/交易）
- 3xxx: 市场域（行情/数据源/爬虫）
- 4xxx: 系统域（缓存/数据库/任务/配置）
- 5xxx: 监控域（告警/通知）
"""

import sys
from enum import Enum

if sys.version_info >= (3, 11):
    from enum import StrEnum

    _StrEnumBase = StrEnum
else:

    class _StrEnumBase(str, Enum):  # type: ignore[misc]
        """Python 3.10 兼容 StrEnum"""

        pass


class ErrorCode(_StrEnumBase):
    """业务错误码"""

    # ── 通用 1xxx ──────────────────────────────────────────────────────
    INTERNAL_ERROR = "1001"
    VALIDATION_ERROR = "1002"
    NOT_FOUND = "1003"
    PERMISSION_DENIED = "1004"
    RATE_LIMITED = "1005"
    AUTH_REQUIRED = "1006"
    INVALID_PARAMETER = "1007"
    CONFLICT = "1008"
    TOO_MANY_REQUESTS = "1009"

    # ── 量化域 2xxx ────────────────────────────────────────────────────
    BACKTEST_RUNNING = "2001"
    BACKTEST_FAILED = "2002"
    STRATEGY_NOT_FOUND = "2003"
    STRATEGY_ALREADY_EXISTS = "2004"
    STRATEGY_VALIDATION_FAILED = "2005"
    INSUFFICIENT_DATA = "2006"
    ORDER_REJECTED = "2007"
    ORDER_NOT_FOUND = "2008"
    PORTFOLIO_INSUFFICIENT = "2009"
    FACTOR_CALCULATION_FAILED = "2010"

    # ── 市场域 3xxx ────────────────────────────────────────────────────
    DATA_SOURCE_UNAVAILABLE = "3001"
    QUOTE_NOT_FOUND = "3002"
    MARKET_CLOSED = "3003"
    CRAWLER_RUNNING = "3004"
    CRAWLER_FAILED = "3005"
    DATA_EXPIRED = "3006"
    SYMBOL_NOT_FOUND = "3007"

    # ── 系统域 4xxx ────────────────────────────────────────────────────
    CACHE_UNAVAILABLE = "4001"
    DB_CONNECTION_ERROR = "4002"
    TASK_NOT_FOUND = "4003"
    TASK_TIMEOUT = "4004"
    TASK_QUEUE_FULL = "4005"
    CONFIG_INVALID = "4006"
    FILE_NOT_FOUND = "4007"
    EXPORT_FAILED = "4008"
    IDEMPOTENCY_KEY_REQUIRED = "4009"

    # ── 监控域 5xxx ────────────────────────────────────────────────────
    ALERT_NOT_FOUND = "5001"
    ALERT_ALREADY_EXISTS = "5002"
    NOTIFICATION_FAILED = "5003"
    CHANNEL_NOT_CONFIGURED = "5004"


# ── 错误码到默认消息的映射 ─────────────────────────────────────────────────────

_ERROR_MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.INTERNAL_ERROR: "内部服务错误",
    ErrorCode.VALIDATION_ERROR: "参数验证失败",
    ErrorCode.NOT_FOUND: "资源不存在",
    ErrorCode.PERMISSION_DENIED: "权限不足",
    ErrorCode.RATE_LIMITED: "请求过于频繁",
    ErrorCode.AUTH_REQUIRED: "需要登录",
    ErrorCode.INVALID_PARAMETER: "参数无效",
    ErrorCode.CONFLICT: "资源冲突",
    ErrorCode.TOO_MANY_REQUESTS: "请求过于频繁",
    ErrorCode.BACKTEST_RUNNING: "回测正在执行中",
    ErrorCode.BACKTEST_FAILED: "回测执行失败",
    ErrorCode.STRATEGY_NOT_FOUND: "策略不存在",
    ErrorCode.STRATEGY_ALREADY_EXISTS: "策略已存在",
    ErrorCode.STRATEGY_VALIDATION_FAILED: "策略验证失败",
    ErrorCode.INSUFFICIENT_DATA: "数据不足",
    ErrorCode.ORDER_REJECTED: "订单被拒绝",
    ErrorCode.ORDER_NOT_FOUND: "订单不存在",
    ErrorCode.PORTFOLIO_INSUFFICIENT: "组合资金不足",
    ErrorCode.FACTOR_CALCULATION_FAILED: "因子计算失败",
    ErrorCode.DATA_SOURCE_UNAVAILABLE: "数据源不可用",
    ErrorCode.QUOTE_NOT_FOUND: "行情数据不存在",
    ErrorCode.MARKET_CLOSED: "市场已休市",
    ErrorCode.CRAWLER_RUNNING: "爬虫正在运行",
    ErrorCode.CRAWLER_FAILED: "爬虫执行失败",
    ErrorCode.DATA_EXPIRED: "数据已过期",
    ErrorCode.SYMBOL_NOT_FOUND: "证券代码不存在",
    ErrorCode.CACHE_UNAVAILABLE: "缓存服务不可用",
    ErrorCode.DB_CONNECTION_ERROR: "数据库连接错误",
    ErrorCode.TASK_NOT_FOUND: "任务不存在",
    ErrorCode.TASK_TIMEOUT: "任务执行超时",
    ErrorCode.TASK_QUEUE_FULL: "任务队列已满",
    ErrorCode.CONFIG_INVALID: "配置无效",
    ErrorCode.FILE_NOT_FOUND: "文件不存在",
    ErrorCode.EXPORT_FAILED: "导出失败",
    ErrorCode.IDEMPOTENCY_KEY_REQUIRED: "写接口必须携带 X-Idempotency-Key 请求头",
    ErrorCode.ALERT_NOT_FOUND: "告警规则不存在",
    ErrorCode.ALERT_ALREADY_EXISTS: "告警规则已存在",
    ErrorCode.NOTIFICATION_FAILED: "通知发送失败",
    ErrorCode.CHANNEL_NOT_CONFIGURED: "通知渠道未配置",
}


def get_error_message(code: ErrorCode) -> str:
    """获取错误码对应的默认消息。"""
    return _ERROR_MESSAGES.get(code, "未知错误")
