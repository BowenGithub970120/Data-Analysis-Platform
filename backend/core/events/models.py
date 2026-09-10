"""
领域事件模型

定义事件类型枚举和领域事件数据类。
"""

import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

# Python 3.11+ 原生 StrEnum；3.10 回退到 (str, Enum) 兼容实现
# 修复: Python 3.13 下 _StrEnumBase(str, StrEnum) 会产生 MRO 冲突，
#       改为 >= 3.11 直接继承 StrEnum，不再使用多重继承。
if sys.version_info >= (3, 11):
    from enum import StrEnum as _StrEnumBase
else:

    class _StrEnumBase(str, Enum):  # type: ignore[misc]
        """Python 3.10 兼容 StrEnum"""

        pass


class EventType(_StrEnumBase):
    """事件类型枚举（按域分组，编码规则：{域}.{动作}）"""

    # ── 量化域 (quant.*) ────────────────────────────────────────────────
    BACKTEST_COMPLETED = "quant.backtest_completed"
    BACKTEST_FAILED = "quant.backtest_failed"
    STRATEGY_CREATED = "quant.strategy_created"
    STRATEGY_UPDATED = "quant.strategy_updated"
    STRATEGY_DELETED = "quant.strategy_deleted"
    ORDER_EXECUTED = "quant.order_executed"

    # ── 策略域 (strategies.*) ───────────────────────────────────────────
    FACTOR_CALCULATED = "strategies.factor_calculated"  # ADR-026：因子计算完成（统一至 core 总线）

    # ── 监控域 (monitor.*) ──────────────────────────────────────────────
    ALERT_TRIGGERED = "monitor.alert_triggered"
    ALERT_RESOLVED = "monitor.alert_resolved"

    # ── 市场域 (market.*) ──────────────────────────────────────────────
    CRAWL_COMPLETED = "market.crawl_completed"
    CRAWL_FAILED = "market.crawl_failed"
    DATA_UPDATED = "market.data_updated"
    NORMALIZED = "market.normalized"  # ADR-025：归一化完成（采集→归一化链路）

    # ── 分析域 (analytics.*) ───────────────────────────────────────────
    READ_MODEL_STALE = "analytics.read_model_stale"  # ADR-025：读模型需刷新

    # ── 系统域 (system.*) ──────────────────────────────────────────────
    USER_LOGIN = "system.user_login"
    USER_CREATED = "system.user_created"
    TASK_COMPLETED = "system.task_completed"
    TASK_FAILED = "system.task_failed"
    CACHE_INVALIDATED = "system.cache_invalidated"


@dataclass
class DomainEvent:
    """领域事件

    Attributes:
        type: 事件类型（EventType 枚举值）
        aggregate_id: 聚合根 ID（如回测 ID、策略 ID）
        payload: 事件负载（事件相关数据）
        timestamp: 事件发生时间（UTC，自动填充）
        request_id: 关联的请求追踪 ID（可选，由中间件自动注入）
        metadata: 额外元数据（版本号、操作者等）
    """

    type: EventType
    aggregate_id: str
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    request_id: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def type_domain(self) -> str:
        """事件域（如 'quant', 'monitor'）"""
        return self.type.value.split(".")[0] if "." in self.type.value else ""

    def __str__(self) -> str:
        return (
            f"DomainEvent(type={self.type.value}, "
            f"aggregate_id={self.aggregate_id}, "
            f"timestamp={self.timestamp.isoformat()})"
        )
