"""库存分析领域 - 实体定义

包含产品(Product)、库存记录(InventoryRecord)、仓库(Warehouse)实体
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Product:
    """产品实体"""

    name: str
    sku: str
    id: str = ""
    description: str = ""
    category: str = ""
    price: float = 0.0
    cost: float = 0.0
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()

    def update_info(
        self,
        name: str | None = None,
        description: str | None = None,
        category: str | None = None,
        price: float | None = None,
        cost: float | None = None,
    ) -> None:
        """更新产品信息"""
        if name is not None:
            self.name = name
        if description is not None:
            self.description = description
        if category is not None:
            self.category = category
        if price is not None:
            self.price = price
        if cost is not None:
            self.cost = cost
        self.updated_at = datetime.now()

    def update_sku(self, sku: str) -> None:
        """更新SKU"""
        self.sku = sku
        self.updated_at = datetime.now()

    def calculate_profit_margin(self) -> float:
        """计算利润率"""
        if self.price == 0:
            return 0.0
        return round(((self.price - self.cost) / self.price) * 100, 2)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "sku": self.sku,
            "description": self.description,
            "category": self.category,
            "price": self.price,
            "cost": self.cost,
            "profitMargin": self.calculate_profit_margin(),
            "createdAt": self.created_at.isoformat() if self.created_at else None,
            "updatedAt": self.updated_at.isoformat() if self.updated_at else None,
        }


@dataclass
class Warehouse:
    """仓库实体"""

    name: str
    id: str = ""
    location: str = ""
    capacity: int = 0
    manager: str = ""
    contact: str = ""
    enabled: bool = True
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()

    def update_info(
        self,
        name: str | None = None,
        location: str | None = None,
        capacity: int | None = None,
        manager: str | None = None,
        contact: str | None = None,
    ) -> None:
        """更新仓库信息"""
        if name is not None:
            self.name = name
        if location is not None:
            self.location = location
        if capacity is not None:
            self.capacity = capacity
        if manager is not None:
            self.manager = manager
        if contact is not None:
            self.contact = contact
        self.updated_at = datetime.now()

    def enable(self) -> None:
        """启用仓库"""
        self.enabled = True
        self.updated_at = datetime.now()

    def disable(self) -> None:
        """禁用仓库"""
        self.enabled = False
        self.updated_at = datetime.now()

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "location": self.location,
            "capacity": self.capacity,
            "manager": self.manager,
            "contact": self.contact,
            "enabled": self.enabled,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
            "updatedAt": self.updated_at.isoformat() if self.updated_at else None,
        }


@dataclass
class InventoryRecord:
    """库存记录实体"""

    product_id: str
    warehouse_id: str
    id: str = ""
    quantity: int = 0
    min_quantity: int = 0
    max_quantity: int = 999999
    status: str = "in_stock"
    last_inbound: datetime | None = None
    last_outbound: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()
        # 自动更新状态
        self._update_status()

    def _update_status(self) -> None:
        """根据数量更新状态"""
        if self.quantity <= 0:
            self.status = "out_of_stock"
        elif self.quantity <= self.min_quantity:
            self.status = "low_stock"
        elif self.quantity >= self.max_quantity:
            self.status = "overstocked"
        else:
            self.status = "in_stock"

    def inbound(self, quantity: int) -> None:
        """入库操作"""
        if quantity <= 0:
            raise ValueError("入库数量必须大于0")
        self.quantity += quantity
        self.last_inbound = datetime.now()
        self.updated_at = datetime.now()
        # 入库后状态更新：不自动设为overstocked，保持in_stock
        if self.quantity <= 0:
            self.status = "out_of_stock"
        elif self.quantity <= self.min_quantity:
            self.status = "low_stock"
        else:
            self.status = "in_stock"

    def outbound(self, quantity: int) -> None:
        """出库操作"""
        if quantity <= 0:
            raise ValueError("出库数量必须大于0")
        if self.quantity < quantity:
            raise ValueError("库存不足")
        self.quantity -= quantity
        self.last_outbound = datetime.now()
        self.updated_at = datetime.now()
        self._update_status()

    def adjust(self, quantity: int) -> None:
        """调整库存"""
        self.quantity = quantity
        self.updated_at = datetime.now()
        self._update_status()

    def set_min_quantity(self, min_quantity: int) -> None:
        """设置安全库存"""
        if min_quantity < 0:
            raise ValueError("安全库存不能为负数")
        self.min_quantity = min_quantity
        self.updated_at = datetime.now()
        self._update_status()

    def set_max_quantity(self, max_quantity: int) -> None:
        """设置最大库存"""
        if max_quantity < self.min_quantity:
            raise ValueError("最大库存不能小于安全库存")
        self.max_quantity = max_quantity
        self.updated_at = datetime.now()
        self._update_status()

    def is_low_stock(self) -> bool:
        """判断是否低库存"""
        return 0 < self.quantity <= self.min_quantity

    def is_out_of_stock(self) -> bool:
        """判断是否缺货"""
        return self.quantity <= 0

    def is_overstocked(self) -> bool:
        """判断是否超储"""
        return self.quantity >= self.max_quantity

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "productId": self.product_id,
            "warehouseId": self.warehouse_id,
            "quantity": self.quantity,
            "minQuantity": self.min_quantity,
            "maxQuantity": self.max_quantity,
            "status": self.status,
            "isLowStock": self.is_low_stock(),
            "isOutOfStock": self.is_out_of_stock(),
            "isOverstocked": self.is_overstocked(),
            "lastInbound": self.last_inbound.isoformat() if self.last_inbound else None,
            "lastOutbound": self.last_outbound.isoformat() if self.last_outbound else None,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
            "updatedAt": self.updated_at.isoformat() if self.updated_at else None,
        }
