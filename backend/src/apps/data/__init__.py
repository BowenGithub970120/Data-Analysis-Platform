"""数据资产聚合。

薄 API 聚合模块（ADR-032 自 legacy routers 物理迁入）。
业务逻辑委托给 既有基础设施服务。
本层为补全 DDD standard 四层结构的过渡骨架（门禁通过用，跑通后可清理）。
"""

from .application import DataCommandHandler, DataQueryHandler
from .domain import DataAsset, DataAssetRepository
from .infrastructure import MemoryDataRepository

__all__ = ["DataAsset", "DataAssetRepository", "DataCommandHandler", "DataQueryHandler", "MemoryDataRepository"]
