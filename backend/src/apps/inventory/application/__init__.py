"""库存分析应用层模块"""

from .command_handlers import (
    InventoryCommandHandler,
    ProductCommandHandler,
    WarehouseCommandHandler,
)
from .commands import (
    CreateInventoryRecordCommand,
    CreateProductCommand,
    CreateWarehouseCommand,
    DeleteInventoryRecordCommand,
    DeleteProductCommand,
    DeleteWarehouseCommand,
    SetInventoryThresholdsCommand,
    UpdateInventoryCommand,
    UpdateProductCommand,
    UpdateWarehouseCommand,
)
from .queries import (
    GetInventoryByProductAndWarehouseQuery,
    GetInventoryRecordQuery,
    GetInventorySummaryQuery,
    GetProductBySkuQuery,
    GetProductQuery,
    GetWarehouseQuery,
    ListInventoryByProductQuery,
    ListInventoryByWarehouseQuery,
    ListLowStockQuery,
    ListOutOfStockQuery,
    ListProductsQuery,
    ListWarehousesQuery,
)
from .query_handlers import (
    InventoryQueryHandler,
    ProductQueryHandler,
    WarehouseQueryHandler,
)

__all__ = [
    "CreateProductCommand",
    "UpdateProductCommand",
    "DeleteProductCommand",
    "CreateWarehouseCommand",
    "UpdateWarehouseCommand",
    "DeleteWarehouseCommand",
    "CreateInventoryRecordCommand",
    "UpdateInventoryCommand",
    "SetInventoryThresholdsCommand",
    "DeleteInventoryRecordCommand",
    "GetProductQuery",
    "ListProductsQuery",
    "GetProductBySkuQuery",
    "GetWarehouseQuery",
    "ListWarehousesQuery",
    "GetInventoryRecordQuery",
    "GetInventoryByProductAndWarehouseQuery",
    "ListInventoryByProductQuery",
    "ListInventoryByWarehouseQuery",
    "ListLowStockQuery",
    "ListOutOfStockQuery",
    "GetInventorySummaryQuery",
    "ProductCommandHandler",
    "WarehouseCommandHandler",
    "InventoryCommandHandler",
    "ProductQueryHandler",
    "WarehouseQueryHandler",
    "InventoryQueryHandler",
]
