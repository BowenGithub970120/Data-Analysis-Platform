"""
Market Data 模型层

定义市场数据业务域的数据模型。
遵循架构决策 ADR-003：分层架构演进
"""

from backend.src.shared.schemas.market.product import (
    AggregatedDataPoint,
    AggregatedResponse,
    AggregatedSeries,
    BatchDeleteRequest,
    ProductCreate,
    ProductQuery,
    ProductResponse,
    ProductStatistics,
    ProductUpdate,
)

__all__ = [
    "ProductCreate",
    "ProductUpdate",
    "ProductQuery",
    "ProductResponse",
    "ProductStatistics",
    "AggregatedDataPoint",
    "AggregatedSeries",
    "AggregatedResponse",
    "BatchDeleteRequest",
]
