"""库存分析模块 - Inventory Management System

完整的DDD四层架构实现：
- domain: 领域层（实体、值对象、领域服务、仓储接口）
- application: 应用层（命令、查询、命令处理器、查询处理器）
- infrastructure: 基础设施层（仓储实现）
- api: API层（Schema、控制器）
"""

from .api import router
from .application import (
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
from .domain import (
    InventoryQuantity,
    InventoryRecord,
    InventoryService,
    Product,
    ProductPrice,
    ProductService,
    StockAlert,
    Warehouse,
    WarehouseService,
)

__all__ = [
    "Product",
    "Warehouse",
    "InventoryRecord",
    "InventoryQuantity",
    "ProductPrice",
    "InventoryService",
    "ProductService",
    "WarehouseService",
    "StockAlert",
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
    "router",
]
