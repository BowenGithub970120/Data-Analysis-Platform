"""库存分析领域 - 领域服务定义

包含库存验证服务(InventoryService)、产品服务(ProductService)、仓库服务(WarehouseService)
"""

from dataclasses import dataclass
from datetime import datetime

from .entities import InventoryRecord, Product, Warehouse


@dataclass
class StockAlert:
    """库存预警信息"""

    alert_type: str  # "out_of_stock", "low_stock", "overstocked"
    message: str
    product_id: str
    warehouse_id: str
    quantity: int
    timestamp: datetime


class InventoryService:
    """库存领域服务"""

    @staticmethod
    def validate_inventory_record(record: InventoryRecord) -> tuple[bool, str]:
        """验证库存记录的有效性"""
        if not record.product_id:
            return False, "产品ID不能为空"
        if not record.warehouse_id:
            return False, "仓库ID不能为空"
        if record.quantity < 0:
            return False, "库存数量不能为负数"
        if record.min_quantity < 0:
            return False, "安全库存不能为负数"
        if record.max_quantity < record.min_quantity:
            return False, "最大库存不能小于安全库存"
        valid_statuses = ["in_stock", "out_of_stock", "low_stock", "overstocked"]
        if record.status not in valid_statuses:
            return False, f"无效的状态: {record.status}"
        return True, ""

    @staticmethod
    def can_inbound(record: InventoryRecord, quantity: int) -> tuple[bool, str]:
        """检查是否可以入库"""
        if quantity <= 0:
            return False, "入库数量必须大于0"
        if record.quantity + quantity > record.max_quantity:
            return False, "超过最大库存"
        return True, ""

    @staticmethod
    def can_outbound(record: InventoryRecord, quantity: int) -> tuple[bool, str]:
        """检查是否可以出库"""
        if quantity <= 0:
            return False, "出库数量必须大于0"
        if record.quantity < quantity:
            return False, "库存不足"
        return True, ""

    @staticmethod
    def check_stock_alert(record: InventoryRecord) -> StockAlert | None:
        """检查库存预警"""
        if record.is_out_of_stock():
            return StockAlert(
                alert_type="out_of_stock",
                message=f"产品 {record.product_id} 在仓库 {record.warehouse_id} 已缺货",
                product_id=record.product_id,
                warehouse_id=record.warehouse_id,
                quantity=record.quantity,
                timestamp=datetime.now(),
            )
        elif record.is_low_stock():
            return StockAlert(
                alert_type="low_stock",
                message=f"产品 {record.product_id} 在仓库 {record.warehouse_id} 库存过低",
                product_id=record.product_id,
                warehouse_id=record.warehouse_id,
                quantity=record.quantity,
                timestamp=datetime.now(),
            )
        elif record.is_overstocked():
            return StockAlert(
                alert_type="overstocked",
                message=f"产品 {record.product_id} 在仓库 {record.warehouse_id} 库存超储",
                product_id=record.product_id,
                warehouse_id=record.warehouse_id,
                quantity=record.quantity,
                timestamp=datetime.now(),
            )
        return None

    @staticmethod
    def calculate_inventory_value(record: InventoryRecord, product: Product) -> float:
        """计算库存价值"""
        return record.quantity * product.cost


class ProductService:
    """产品领域服务"""

    @staticmethod
    def validate_product(product: Product) -> tuple[bool, str]:
        """验证产品的有效性"""
        if not product.name:
            return False, "产品名称不能为空"
        if not product.sku:
            return False, "SKU不能为空"
        if product.price < 0:
            return False, "售价不能为负数"
        if product.cost < 0:
            return False, "成本价不能为负数"
        return True, ""

    @staticmethod
    def can_delete(product: Product, inventory_records: list[InventoryRecord]) -> tuple[bool, str]:
        """检查是否可以删除产品"""
        for record in inventory_records:
            if record.product_id == product.id and record.quantity > 0:
                return False, f"产品 {product.name} 有库存记录，无法删除"
        return True, ""

    @staticmethod
    def generate_sku(prefix: str, sequence: int) -> str:
        """生成SKU"""
        return f"{prefix}{sequence:06d}"


class WarehouseService:
    """仓库领域服务"""

    @staticmethod
    def validate_warehouse(warehouse: Warehouse) -> tuple[bool, str]:
        """验证仓库的有效性"""
        if not warehouse.name:
            return False, "仓库名称不能为空"
        if warehouse.capacity < 0:
            return False, "容量不能为负数"
        return True, ""

    @staticmethod
    def can_delete(warehouse: Warehouse, inventory_records: list[InventoryRecord]) -> tuple[bool, str]:
        """检查是否可以删除仓库"""
        for record in inventory_records:
            if record.warehouse_id == warehouse.id and record.quantity > 0:
                return False, f"仓库 {warehouse.name} 有库存记录，无法删除"
        return True, ""

    @staticmethod
    def calculate_utilization(warehouse: Warehouse, current_quantity: int) -> float:
        """计算仓库利用率"""
        if warehouse.capacity == 0:
            return 0.0
        return round((current_quantity / warehouse.capacity) * 100, 2)
