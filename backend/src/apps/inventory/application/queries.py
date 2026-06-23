"""库存分析应用层 - 查询定义

定义应用层的查询（Query Pattern）
"""

from dataclasses import dataclass


@dataclass
class GetProductQuery:
    """获取产品查询"""

    product_id: str


@dataclass
class ListProductsQuery:
    """列出产品查询"""

    skip: int = 0
    limit: int = 100
    category: str | None = None
    search: str | None = None


@dataclass
class GetProductBySkuQuery:
    """根据SKU获取产品查询"""

    sku: str


@dataclass
class GetWarehouseQuery:
    """获取仓库查询"""

    warehouse_id: str


@dataclass
class ListWarehousesQuery:
    """列出仓库查询"""

    skip: int = 0
    limit: int = 100
    enabled_only: bool = False


@dataclass
class GetInventoryRecordQuery:
    """获取库存记录查询"""

    record_id: str


@dataclass
class GetInventoryByProductAndWarehouseQuery:
    """根据产品和仓库获取库存记录查询"""

    product_id: str
    warehouse_id: str


@dataclass
class ListInventoryByProductQuery:
    """列出指定产品的所有库存记录查询"""

    product_id: str


@dataclass
class ListInventoryByWarehouseQuery:
    """列出指定仓库的所有库存记录查询"""

    warehouse_id: str


@dataclass
class ListLowStockQuery:
    """列出低库存记录查询"""

    warehouse_id: str | None = None


@dataclass
class ListOutOfStockQuery:
    """列出缺货记录查询"""

    warehouse_id: str | None = None


@dataclass
class GetInventorySummaryQuery:
    """获取库存汇总查询"""

    warehouse_id: str | None = None
