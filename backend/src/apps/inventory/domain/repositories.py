"""库存分析领域 - 仓储接口定义

定义领域模型的仓储接口（Repository Pattern）
"""

from abc import ABC, abstractmethod

from .entities import InventoryRecord, Product, Warehouse


class ProductRepository(ABC):
    """产品仓储接口"""

    @abstractmethod
    def get_by_id(self, product_id: str) -> Product | None:
        """根据ID获取产品"""
        raise NotImplementedError()

    @abstractmethod
    def get_by_sku(self, sku: str) -> Product | None:
        """根据SKU获取产品"""
        raise NotImplementedError()

    @abstractmethod
    def list_all(self, skip: int = 0, limit: int = 100) -> list[Product]:
        """列出所有产品"""
        raise NotImplementedError()

    @abstractmethod
    def create(self, product: Product) -> Product:
        """创建产品"""
        raise NotImplementedError()

    @abstractmethod
    def update(self, product: Product) -> Product:
        """更新产品"""
        raise NotImplementedError()

    @abstractmethod
    def delete(self, product_id: str) -> bool:
        """删除产品"""
        raise NotImplementedError()

    @abstractmethod
    def exists_by_sku(self, sku: str) -> bool:
        """检查SKU是否存在"""
        raise NotImplementedError()


class WarehouseRepository(ABC):
    """仓库仓储接口"""

    @abstractmethod
    def get_by_id(self, warehouse_id: str) -> Warehouse | None:
        """根据ID获取仓库"""
        raise NotImplementedError()

    @abstractmethod
    def list_all(self, skip: int = 0, limit: int = 100) -> list[Warehouse]:
        """列出所有仓库"""
        raise NotImplementedError()

    @abstractmethod
    def create(self, warehouse: Warehouse) -> Warehouse:
        """创建仓库"""
        raise NotImplementedError()

    @abstractmethod
    def update(self, warehouse: Warehouse) -> Warehouse:
        """更新仓库"""
        raise NotImplementedError()

    @abstractmethod
    def delete(self, warehouse_id: str) -> bool:
        """删除仓库"""
        raise NotImplementedError()


class InventoryRecordRepository(ABC):
    """库存记录仓储接口"""

    @abstractmethod
    def get_by_id(self, record_id: str) -> InventoryRecord | None:
        """根据ID获取库存记录"""
        raise NotImplementedError()

    @abstractmethod
    def get_by_product_and_warehouse(self, product_id: str, warehouse_id: str) -> InventoryRecord | None:
        """根据产品和仓库获取库存记录"""
        raise NotImplementedError()

    @abstractmethod
    def list_by_product(self, product_id: str) -> list[InventoryRecord]:
        """列出指定产品的所有库存记录"""
        raise NotImplementedError()

    @abstractmethod
    def list_by_warehouse(self, warehouse_id: str) -> list[InventoryRecord]:
        """列出指定仓库的所有库存记录"""
        raise NotImplementedError()

    @abstractmethod
    def list_all(self) -> list[InventoryRecord]:
        """列出所有库存记录"""
        raise NotImplementedError()

    @abstractmethod
    def list_low_stock(self) -> list[InventoryRecord]:
        """列出低库存记录"""
        raise NotImplementedError()

    @abstractmethod
    def list_out_of_stock(self) -> list[InventoryRecord]:
        """列出缺货记录"""
        raise NotImplementedError()

    @abstractmethod
    def create(self, record: InventoryRecord) -> InventoryRecord:
        """创建库存记录"""
        raise NotImplementedError()

    @abstractmethod
    def update(self, record: InventoryRecord) -> InventoryRecord:
        """更新库存记录"""
        raise NotImplementedError()

    @abstractmethod
    def delete(self, record_id: str) -> bool:
        """删除库存记录"""
        raise NotImplementedError()
