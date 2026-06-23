"""库存分析API层模块"""

from .controllers import router
from .schemas import (
    InventoryRecordCreateRequest,
    InventoryRecordResponse,
    InventorySummaryResponse,
    InventoryThresholdsRequest,
    InventoryUpdateRequest,
    ProductCreateRequest,
    ProductResponse,
    ProductUpdateRequest,
    StockAlertResponse,
    WarehouseCreateRequest,
    WarehouseResponse,
    WarehouseUpdateRequest,
)

__all__ = [
    "ProductCreateRequest",
    "ProductUpdateRequest",
    "ProductResponse",
    "WarehouseCreateRequest",
    "WarehouseUpdateRequest",
    "WarehouseResponse",
    "InventoryRecordCreateRequest",
    "InventoryUpdateRequest",
    "InventoryThresholdsRequest",
    "InventoryRecordResponse",
    "InventorySummaryResponse",
    "StockAlertResponse",
    "router",
]
