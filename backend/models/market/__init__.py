"""
Market Data 分层架构 - 模型层

定义市场数据业务域的数据模型。
遵循架构决策 ADR-003：分层架构演进
"""

from datetime import datetime  # noqa: F401
from typing import Optional  # noqa: F401

from pydantic import BaseModel, ConfigDict, Field

# ─────────────────────────────────────────────────────────────────────────────
# 请求/响应模型
# ─────────────────────────────────────────────────────────────────────────────


class ProductCreate(BaseModel):
    """产品数据创建模型（英文字段名，中文别名兼容已有前端）"""

    model_config = {"populate_by_name": True}

    factory_number: str | None = Field(None, alias="厂号")
    product_name: str | None = Field(None, alias="产品名称")
    product_category: str | None = Field(None, alias="产品分类")
    supply_type: str | None = Field(None, alias="供货类型")
    origin: str | None = Field(None, alias="产地")
    price: str | None = Field(None)
    price_unit: str | None = Field(None, alias="价格单位")
    price_per_ton: float | None = Field(None, alias="价格_元_吨")
    quantity: str | None = Field(None)
    quantity_unit: str | None = Field(None, alias="数量单位")
    quantity_ton: float | None = Field(None, alias="数量_吨")
    warehouse: str | None = Field(None)
    update_time: str | None = Field(None, alias="更新时间")
    url: str | None = Field(None, alias="链接")
    crawl_time: str | None = Field(None, alias="爬取时间")


class ProductUpdate(BaseModel):
    """产品数据更新模型"""

    model_config = {"populate_by_name": True}

    factory_number: str | None = Field(None, alias="厂号")
    product_name: str | None = Field(None, alias="产品名称")
    product_category: str | None = Field(None, alias="产品分类")
    supply_type: str | None = Field(None, alias="供货类型")
    origin: str | None = Field(None, alias="产地")
    price: str | None = Field(None)
    price_unit: str | None = Field(None, alias="价格单位")
    price_per_ton: float | None = Field(None, alias="价格_元_吨")
    quantity: str | None = Field(None)
    quantity_unit: str | None = Field(None, alias="数量单位")
    quantity_ton: float | None = Field(None, alias="数量_吨")
    warehouse: str | None = Field(None)
    update_time: str | None = Field(None, alias="更新时间")
    url: str | None = Field(None, alias="链接")


class ProductQuery(BaseModel):
    """产品查询参数模型"""

    model_config = ConfigDict(
        populate_by_name=True,  # 支持按字段名访问
    )

    page: int = Field(1, ge=1, description="页码")
    page_size: int = Field(20, ge=1, le=10000, description="每页条数")

    # 关键词搜索
    keyword: str | None = Field(None, description="关键词搜索")

    # 精确筛选（使用 camelCase 别名兼容前端）
    product_name: str | None = Field(None, alias="productName", description="产品名称")
    factory_number: str | None = Field(None, alias="factoryNumber", description="厂号")
    category: str | None = Field(None, description="产品分类")
    supply_type: str | None = Field(None, alias="supplyType", description="供货类型")
    location: str | None = Field(None, description="产地")
    warehouse: str | None = Field(None, description="仓库")

    # 范围筛选（使用 camelCase 别名兼容前端）
    price_min: float | None = Field(None, alias="priceMin", description="最低价格")
    price_max: float | None = Field(None, alias="priceMax", description="最高价格")
    quantity_min: float | None = Field(None, alias="quantityMin", description="最小数量")
    quantity_max: float | None = Field(None, alias="quantityMax", description="最大数量")
    start_date: str | None = Field(None, alias="startDate", description="开始日期")
    end_date: str | None = Field(None, alias="endDate", description="结束日期")

    # 排序（使用 camelCase 别名兼容前端）
    sort_by: str | None = Field(None, alias="sortBy", description="排序字段")
    sort_order: str = Field("desc", description="排序方向: asc/desc")


class ProductResponse(BaseModel):
    """产品响应模型"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    factory_number: str | None = Field(None, alias="厂号")
    product_name: str | None = Field(None, alias="产品名称")
    product_category: str | None = Field(None, alias="产品分类")
    supply_type: str | None = Field(None, alias="供货类型")
    origin: str | None = Field(None, alias="产地")
    price: str | None = Field(None)
    price_unit: str | None = Field(None, alias="价格单位")
    price_per_ton: float | None = Field(None, alias="价格_元_吨")
    quantity: str | None = Field(None)
    quantity_unit: str | None = Field(None, alias="数量单位")
    quantity_ton: float | None = Field(None, alias="数量_吨")
    warehouse: str | None = Field(None)
    update_time: str | None = Field(None, alias="更新时间")
    url: str | None = Field(None, alias="链接")
    crawl_time: str | None = Field(None, alias="爬取时间")


class ProductStatistics(BaseModel):
    """产品统计模型"""

    total_count: int = Field(..., alias="totalCount")
    category_count: int = Field(..., alias="categoryCount")
    location_count: int = Field(..., alias="locationCount")
    warehouse_count: int = Field(..., alias="warehouseCount")


class AggregatedDataPoint(BaseModel):
    """聚合数据点"""

    date: str
    avg_price: float | None
    total_quantity: float | None
    record_count: int


class AggregatedSeries(BaseModel):
    """聚合数据系列"""

    label: str
    data: list[AggregatedDataPoint]


class AggregatedResponse(BaseModel):
    """聚合查询响应"""

    data: dict[str, list[dict]]
    total_series: int
    total_points: int
    filters_applied: dict


class BatchDeleteRequest(BaseModel):
    """批量删除请求"""

    ids: list[int] = Field(..., min_length=1)
