"""
Market Data 服务层

业务逻辑层，封装产品数据的业务操作。
遵循架构决策 ADR-003：分层架构演进

职责：
1. 编排 Repository 层操作
2. 业务规则验证
3. 事务管理（未来）
4. 业务事件发布（未来）
"""

from backend.src.apps.market_data.infrastructure.market.product_repository import ProductRepository
from backend.src.apps.market_data.infrastructure.market.product_service import ProductService

__all__ = [
    "ProductRepository",
    "ProductService",
]
