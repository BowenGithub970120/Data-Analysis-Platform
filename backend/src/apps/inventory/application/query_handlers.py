"""库存分析应用层 - 查询处理器

处理应用层的查询（Query Handler Pattern）
"""

from ..domain.entities import InventoryRecord, Product, Warehouse
from ..domain.repositories import (
    InventoryRecordRepository,
    ProductRepository,
    WarehouseRepository,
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


class ProductQueryHandler:
    """产品查询处理器"""

    def __init__(self, product_repository: ProductRepository):
        self._product_repository = product_repository

    def handle_get_product(self, query: GetProductQuery) -> Product | None:
        """处理获取产品查询"""
        return self._product_repository.get_by_id(query.product_id)

    def handle_list_products(self, query: ListProductsQuery) -> list[Product]:
        """处理列出产品查询"""
        products = self._product_repository.list_all(skip=query.skip, limit=query.limit)

        # 按分类过滤
        if query.category:
            products = [p for p in products if p.category == query.category]

        # 搜索过滤（名称或SKU）
        if query.search:
            search_lower = query.search.lower()
            products = [p for p in products if search_lower in p.name.lower() or search_lower in p.sku.lower()]

        return products

    def handle_get_product_by_sku(self, query: GetProductBySkuQuery) -> Product | None:
        """处理根据SKU获取产品查询"""
        return self._product_repository.get_by_sku(query.sku)


class WarehouseQueryHandler:
    """仓库查询处理器"""

    def __init__(self, warehouse_repository: WarehouseRepository):
        self._warehouse_repository = warehouse_repository

    def handle_get_warehouse(self, query: GetWarehouseQuery) -> Warehouse | None:
        """处理获取仓库查询"""
        return self._warehouse_repository.get_by_id(query.warehouse_id)

    def handle_list_warehouses(self, query: ListWarehousesQuery) -> list[Warehouse]:
        """处理列出仓库查询"""
        warehouses = self._warehouse_repository.list_all(skip=query.skip, limit=query.limit)

        # 只显示启用的仓库
        if query.enabled_only:
            warehouses = [w for w in warehouses if w.enabled]

        return warehouses


class InventoryQueryHandler:
    """库存记录查询处理器"""

    def __init__(
        self,
        inventory_repository: InventoryRecordRepository,
        product_repository: ProductRepository,
    ):
        self._inventory_repository = inventory_repository
        self._product_repository = product_repository

    def handle_get_inventory_record(self, query: GetInventoryRecordQuery) -> InventoryRecord | None:
        """处理获取库存记录查询"""
        return self._inventory_repository.get_by_id(query.record_id)

    def handle_get_inventory_by_product_and_warehouse(
        self, query: GetInventoryByProductAndWarehouseQuery
    ) -> InventoryRecord | None:
        """处理根据产品和仓库获取库存记录查询"""
        return self._inventory_repository.get_by_product_and_warehouse(query.product_id, query.warehouse_id)

    def handle_list_inventory_by_product(self, query: ListInventoryByProductQuery) -> list[InventoryRecord]:
        """处理列出指定产品的所有库存记录查询"""
        return self._inventory_repository.list_by_product(query.product_id)

    def handle_list_inventory_by_warehouse(self, query: ListInventoryByWarehouseQuery) -> list[InventoryRecord]:
        """处理列出指定仓库的所有库存记录查询"""
        return self._inventory_repository.list_by_warehouse(query.warehouse_id)

    def handle_list_low_stock(self, query: ListLowStockQuery) -> list[InventoryRecord]:
        """处理列出低库存记录查询"""
        records = self._inventory_repository.list_low_stock()

        # 按仓库过滤
        if query.warehouse_id:
            records = [r for r in records if r.warehouse_id == query.warehouse_id]

        return records

    def handle_list_out_of_stock(self, query: ListOutOfStockQuery) -> list[InventoryRecord]:
        """处理列出缺货记录查询"""
        records = self._inventory_repository.list_out_of_stock()

        # 按仓库过滤
        if query.warehouse_id:
            records = [r for r in records if r.warehouse_id == query.warehouse_id]

        return records

    def handle_get_inventory_summary(self, query: GetInventorySummaryQuery) -> dict:
        """处理获取库存汇总查询"""
        # 获取所有库存记录
        all_records = self._inventory_repository.list_all()

        # 按仓库过滤
        if query.warehouse_id:
            all_records = [r for r in all_records if r.warehouse_id == query.warehouse_id]

        # 计算汇总
        total_quantity = sum(r.quantity for r in all_records)
        low_stock_count = sum(1 for r in all_records if r.is_low_stock())
        out_of_stock_count = sum(1 for r in all_records if r.is_out_of_stock())
        overstocked_count = sum(1 for r in all_records if r.is_overstocked())

        # 计算库存价值
        total_value = 0.0
        for record in all_records:
            product = self._product_repository.get_by_id(record.product_id)
            if product:
                total_value += record.quantity * product.cost

        return {
            "totalRecords": len(all_records),
            "totalQuantity": total_quantity,
            "lowStockCount": low_stock_count,
            "outOfStockCount": out_of_stock_count,
            "overstockedCount": overstocked_count,
            "totalValue": round(total_value, 2),
        }
