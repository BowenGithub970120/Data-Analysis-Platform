"""库存分析API层 - Pydantic模型定义

定义API的请求和响应模型（Schema Pattern）
"""

from pydantic import BaseModel, Field

# ==================== 产品相关Schema ====================


class ProductCreateRequest(BaseModel):
    """创建产品请求"""

    name: str = Field(..., description="产品名称")
    sku: str = Field(..., description="SKU")
    description: str | None = Field("", description="描述")
    category: str | None = Field("", description="分类")
    price: float | None = Field(0.0, description="售价")
    cost: float | None = Field(0.0, description="成本价")


class ProductUpdateRequest(BaseModel):
    """更新产品请求"""

    name: str | None = Field(None, description="产品名称")
    sku: str | None = Field(None, description="SKU")
    description: str | None = Field(None, description="描述")
    category: str | None = Field(None, description="分类")
    price: float | None = Field(None, description="售价")
    cost: float | None = Field(None, description="成本价")


class ProductResponse(BaseModel):
    """产品响应"""

    id: str = Field(..., description="产品ID")
    name: str = Field(..., description="产品名称")
    sku: str = Field(..., description="SKU")
    description: str = Field(..., description="描述")
    category: str = Field(..., description="分类")
    price: float = Field(..., description="售价")
    cost: float = Field(..., description="成本价")
    profitMargin: float = Field(..., description="利润率")
    createdAt: str | None = Field(None, description="创建时间")
    updatedAt: str | None = Field(None, description="更新时间")


# ==================== 仓库相关Schema ====================


class WarehouseCreateRequest(BaseModel):
    """创建仓库请求"""

    name: str = Field(..., description="仓库名称")
    location: str | None = Field("", description="位置")
    capacity: int | None = Field(0, description="容量")
    manager: str | None = Field("", description="管理员")
    contact: str | None = Field("", description="联系方式")


class WarehouseUpdateRequest(BaseModel):
    """更新仓库请求"""

    name: str | None = Field(None, description="仓库名称")
    location: str | None = Field(None, description="位置")
    capacity: int | None = Field(None, description="容量")
    manager: str | None = Field(None, description="管理员")
    contact: str | None = Field(None, description="联系方式")
    enabled: bool | None = Field(None, description="是否启用")


class WarehouseResponse(BaseModel):
    """仓库响应"""

    id: str = Field(..., description="仓库ID")
    name: str = Field(..., description="仓库名称")
    location: str = Field(..., description="位置")
    capacity: int = Field(..., description="容量")
    manager: str = Field(..., description="管理员")
    contact: str = Field(..., description="联系方式")
    enabled: bool = Field(..., description="是否启用")
    createdAt: str | None = Field(None, description="创建时间")
    updatedAt: str | None = Field(None, description="更新时间")


# ==================== 库存记录相关Schema ====================


class InventoryRecordCreateRequest(BaseModel):
    """创建库存记录请求"""

    productId: str = Field(..., description="产品ID")
    warehouseId: str = Field(..., description="仓库ID")
    quantity: int | None = Field(0, description="数量")
    minQuantity: int | None = Field(0, description="安全库存")
    maxQuantity: int | None = Field(999999, description="最大库存")


class InventoryUpdateRequest(BaseModel):
    """更新库存请求"""

    action: str = Field(..., description="操作类型: inbound/outbound/adjust")
    quantity: int = Field(..., description="数量")


class InventoryThresholdsRequest(BaseModel):
    """设置库存阈值请求"""

    minQuantity: int | None = Field(None, description="安全库存")
    maxQuantity: int | None = Field(None, description="最大库存")


class InventoryRecordResponse(BaseModel):
    """库存记录响应"""

    id: str = Field(..., description="记录ID")
    productId: str = Field(..., description="产品ID")
    warehouseId: str = Field(..., description="仓库ID")
    quantity: int = Field(..., description="数量")
    minQuantity: int = Field(..., description="安全库存")
    maxQuantity: int = Field(..., description="最大库存")
    status: str = Field(..., description="状态")
    isLowStock: bool = Field(..., description="是否低库存")
    isOutOfStock: bool = Field(..., description="是否缺货")
    isOverstocked: bool = Field(..., description="是否超储")
    lastInbound: str | None = Field(None, description="最后入库时间")
    lastOutbound: str | None = Field(None, description="最后出库时间")
    createdAt: str | None = Field(None, description="创建时间")
    updatedAt: str | None = Field(None, description="更新时间")


# ==================== 查询和汇总Schema ====================


class InventorySummaryResponse(BaseModel):
    """库存汇总响应"""

    totalRecords: int = Field(..., description="总记录数")
    totalQuantity: int = Field(..., description="总数量")
    lowStockCount: int = Field(..., description="低库存数量")
    outOfStockCount: int = Field(..., description="缺货数量")
    overstockedCount: int = Field(..., description="超储数量")
    totalValue: float = Field(..., description="总价值")


class StockAlertResponse(BaseModel):
    """库存预警响应"""

    alertType: str = Field(..., description="预警类型")
    message: str = Field(..., description="预警消息")
    productId: str = Field(..., description="产品ID")
    warehouseId: str = Field(..., description="仓库ID")
    quantity: int = Field(..., description="数量")
    timestamp: str = Field(..., description="时间戳")
