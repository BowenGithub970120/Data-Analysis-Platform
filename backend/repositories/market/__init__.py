"""
Market Data 仓储层

数据访问层抽象，支持 SQLite 和未来 PostgreSQL 迁移。
遵循架构决策 ADR-003：分层架构演进
"""

from backend.repositories.market.product_repository import ProductRepository

__all__ = [
    "ProductRepository",
]
