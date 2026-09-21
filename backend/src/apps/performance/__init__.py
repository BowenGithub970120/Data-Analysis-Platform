"""绩效分析聚合。

薄 API 聚合模块（ADR-032 自 legacy routers 物理迁入）。
业务逻辑委托给 backend.src.apps.backtest.infrastructure。
本层为补全 DDD standard 四层结构的过渡骨架（门禁通过用，跑通后可清理）。
"""

from .application import PerformanceCommandHandler, PerformanceQueryHandler
from .domain import PerformanceSnapshot, PerformanceSnapshotRepository
from .infrastructure import MemoryPerformanceRepository

__all__ = [
    "PerformanceSnapshot",
    "PerformanceSnapshotRepository",
    "PerformanceCommandHandler",
    "PerformanceQueryHandler",
    "MemoryPerformanceRepository",
]
