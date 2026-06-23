"""库存分析应用层 - 命令定义

定义应用层的命令（Command Pattern）
"""

from dataclasses import dataclass


@dataclass
class CreateProductCommand:
    """创建产品命令"""

    name: str
    sku: str
    description: str = ""
    category: str = ""
    price: float = 0.0
    cost: float = 0.0


@dataclass
class UpdateProductCommand:
    """更新产品命令"""

    product_id: str
    name: str | None = None
    description: str | None = None
    category: str | None = None
    price: float | None = None
    cost: float | None = None
    sku: str | None = None


@dataclass
class DeleteProductCommand:
    """删除产品命令"""

    product_id: str


@dataclass
class CreateWarehouseCommand:
    """创建仓库命令"""

    name: str
    location: str = ""
    capacity: int = 0
    manager: str = ""
    contact: str = ""


@dataclass
class UpdateWarehouseCommand:
    """更新仓库命令"""

    warehouse_id: str
    name: str | None = None
    location: str | None = None
    capacity: int | None = None
    manager: str | None = None
    contact: str | None = None
    enabled: bool | None = None


@dataclass
class DeleteWarehouseCommand:
    """删除仓库命令"""

    warehouse_id: str


@dataclass
class CreateInventoryRecordCommand:
    """创建库存记录命令"""

    product_id: str
    warehouse_id: str
    quantity: int = 0
    min_quantity: int = 0
    max_quantity: int = 999999


@dataclass
class UpdateInventoryCommand:
    """更新库存命令（入库/出库/调整）"""

    record_id: str
    action: str  # "inbound", "outbound", "adjust"
    quantity: int = 0


@dataclass
class SetInventoryThresholdsCommand:
    """设置库存阈值命令"""

    record_id: str
    min_quantity: int | None = None
    max_quantity: int | None = None


@dataclass
class DeleteInventoryRecordCommand:
    """删除库存记录命令"""

    record_id: str
