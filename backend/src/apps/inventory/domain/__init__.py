"""库存分析领域模块"""

from .entities import InventoryRecord, Product, Warehouse
from .repositories import InventoryRecordRepository, ProductRepository, WarehouseRepository
from .services import InventoryService, ProductService, StockAlert, WarehouseService
from .value_objects import InventoryQuantity, ProductPrice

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
    "ProductRepository",
    "WarehouseRepository",
    "InventoryRecordRepository",
]
