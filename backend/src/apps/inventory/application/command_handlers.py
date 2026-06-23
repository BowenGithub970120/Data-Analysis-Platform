"""库存分析应用层 - 命令处理器

处理应用层的命令（Command Handler Pattern）
"""

from ..domain.entities import InventoryRecord, Product, Warehouse
from ..domain.repositories import (
    InventoryRecordRepository,
    ProductRepository,
    WarehouseRepository,
)
from ..domain.services import InventoryService, ProductService, WarehouseService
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


class ProductCommandHandler:
    """产品命令处理器"""

    def __init__(
        self,
        product_repository: ProductRepository,
    ):
        self._product_repository = product_repository

    def handle_create_product(self, command: CreateProductCommand) -> Product:
        """处理创建产品命令"""
        product = Product(
            name=command.name,
            sku=command.sku,
            description=command.description,
            category=command.category,
            price=command.price,
            cost=command.cost,
        )

        # 验证产品
        valid, error = ProductService.validate_product(product)
        if not valid:
            raise ValueError(error)

        # 检查SKU是否已存在
        if self._product_repository.exists_by_sku(command.sku):
            raise ValueError(f"SKU {command.sku} 已存在")

        return self._product_repository.create(product)

    def handle_update_product(self, command: UpdateProductCommand) -> Product:
        """处理更新产品命令"""
        product = self._product_repository.get_by_id(command.product_id)
        if not product:
            raise ValueError(f"产品 {command.product_id} 不存在")

        product.update_info(
            name=command.name,
            description=command.description,
            category=command.category,
            price=command.price,
            cost=command.cost,
        )
        if command.sku is not None:
            product.update_sku(command.sku)

        # 验证产品
        valid, error = ProductService.validate_product(product)
        if not valid:
            raise ValueError(error)

        return self._product_repository.update(product)

    def handle_delete_product(self, command: DeleteProductCommand) -> bool:
        """处理删除产品命令"""
        product = self._product_repository.get_by_id(command.product_id)
        if not product:
            raise ValueError(f"产品 {command.product_id} 不存在")

        # 检查是否可以删除（需要库存记录来判断）
        # 这里简化实现，假设可以删除
        return self._product_repository.delete(command.product_id)


class WarehouseCommandHandler:
    """仓库命令处理器"""

    def __init__(
        self,
        warehouse_repository: WarehouseRepository,
    ):
        self._warehouse_repository = warehouse_repository

    def handle_create_warehouse(self, command: CreateWarehouseCommand) -> Warehouse:
        """处理创建仓库命令"""
        warehouse = Warehouse(
            name=command.name,
            location=command.location,
            capacity=command.capacity,
            manager=command.manager,
            contact=command.contact,
        )

        # 验证仓库
        valid, error = WarehouseService.validate_warehouse(warehouse)
        if not valid:
            raise ValueError(error)

        return self._warehouse_repository.create(warehouse)

    def handle_update_warehouse(self, command: UpdateWarehouseCommand) -> Warehouse:
        """处理更新仓库命令"""
        warehouse = self._warehouse_repository.get_by_id(command.warehouse_id)
        if not warehouse:
            raise ValueError(f"仓库 {command.warehouse_id} 不存在")

        warehouse.update_info(
            name=command.name,
            location=command.location,
            capacity=command.capacity,
            manager=command.manager,
            contact=command.contact,
        )
        if command.enabled is not None:
            if command.enabled:
                warehouse.enable()
            else:
                warehouse.disable()

        # 验证仓库
        valid, error = WarehouseService.validate_warehouse(warehouse)
        if not valid:
            raise ValueError(error)

        return self._warehouse_repository.update(warehouse)

    def handle_delete_warehouse(self, command: DeleteWarehouseCommand) -> bool:
        """处理删除仓库命令"""
        warehouse = self._warehouse_repository.get_by_id(command.warehouse_id)
        if not warehouse:
            raise ValueError(f"仓库 {command.warehouse_id} 不存在")

        return self._warehouse_repository.delete(command.warehouse_id)


class InventoryCommandHandler:
    """库存记录命令处理器"""

    def __init__(
        self,
        inventory_repository: InventoryRecordRepository,
        product_repository: ProductRepository,
        warehouse_repository: WarehouseRepository,
    ):
        self._inventory_repository = inventory_repository
        self._product_repository = product_repository
        self._warehouse_repository = warehouse_repository

    def handle_create_inventory_record(self, command: CreateInventoryRecordCommand) -> InventoryRecord:
        """处理创建库存记录命令"""
        # 验证产品和仓库是否存在
        product = self._product_repository.get_by_id(command.product_id)
        if not product:
            raise ValueError(f"产品 {command.product_id} 不存在")

        warehouse = self._warehouse_repository.get_by_id(command.warehouse_id)
        if not warehouse:
            raise ValueError(f"仓库 {command.warehouse_id} 不存在")

        record = InventoryRecord(
            product_id=command.product_id,
            warehouse_id=command.warehouse_id,
            quantity=command.quantity,
            min_quantity=command.min_quantity,
            max_quantity=command.max_quantity,
        )

        # 验证库存记录
        valid, error = InventoryService.validate_inventory_record(record)
        if not valid:
            raise ValueError(error)

        return self._inventory_repository.create(record)

    def handle_update_inventory(self, command: UpdateInventoryCommand) -> InventoryRecord:
        """处理更新库存命令（入库/出库/调整）"""
        record = self._inventory_repository.get_by_id(command.record_id)
        if not record:
            raise ValueError(f"库存记录 {command.record_id} 不存在")

        if command.action == "inbound":
            can_inbound, reason = InventoryService.can_inbound(record, command.quantity)
            if not can_inbound:
                raise ValueError(reason)
            record.inbound(command.quantity)
        elif command.action == "outbound":
            can_outbound, reason = InventoryService.can_outbound(record, command.quantity)
            if not can_outbound:
                raise ValueError(reason)
            record.outbound(command.quantity)
        elif command.action == "adjust":
            record.adjust(command.quantity)
        else:
            raise ValueError(f"无效的行动: {command.action}")

        return self._inventory_repository.update(record)

    def handle_set_inventory_thresholds(self, command: SetInventoryThresholdsCommand) -> InventoryRecord:
        """处理设置库存阈值命令"""
        record = self._inventory_repository.get_by_id(command.record_id)
        if not record:
            raise ValueError(f"库存记录 {command.record_id} 不存在")

        if command.min_quantity is not None:
            record.set_min_quantity(command.min_quantity)
        if command.max_quantity is not None:
            record.set_max_quantity(command.max_quantity)

        return self._inventory_repository.update(record)

    def handle_delete_inventory_record(self, command: DeleteInventoryRecordCommand) -> bool:
        """处理删除库存记录命令"""
        record = self._inventory_repository.get_by_id(command.record_id)
        if not record:
            raise ValueError(f"库存记录 {command.record_id} 不存在")

        return self._inventory_repository.delete(command.record_id)
