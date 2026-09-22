"""
Product Service - 产品服务层

负责产品相关的业务逻辑处理。
遵循分层架构原则：Router -> Service -> Repository -> DataSource

设计原则：
1. 业务逻辑内聚：所有产品相关的业务规则在此处理
2. 依赖注入：通过构造函数注入 Repository
3. 可测试性：Service 可以独立于 Router 测试
"""

import logging
from collections.abc import Iterator
from dataclasses import dataclass

from backend.src.apps.market_data.infrastructure.market import ProductRepository
from backend.src.shared.schemas.market import (
    ProductCreate,
    ProductQuery,
    ProductUpdate,
)

logger = logging.getLogger(__name__)


@dataclass
class CreateProductResult:
    """创建产品结果"""

    success: bool
    product_id: int | None = None
    data: dict | None = None
    error: str | None = None


@dataclass
class UpdateProductResult:
    """更新产品结果"""

    success: bool
    product_id: int
    data: dict | None = None
    not_found: bool = False
    error: str | None = None


@dataclass
class DeleteProductResult:
    """删除产品结果"""

    success: bool
    product_id: int
    error: str | None = None


class ProductService:
    """
    产品服务类

    封装产品相关的所有业务逻辑：
    - CRUD 操作
    - 分页查询
    - 聚合统计
    - 导出功能

    使用依赖注入模式，便于测试和扩展。
    """

    def __init__(self, repository: ProductRepository | None = None):
        """
        初始化服务

        Args:
            repository: 产品仓储实例，默认创建新实例
        """
        self._repository = repository or ProductRepository()
        logger.debug("ProductService initialized")

    # ─────────────────────────────────────────────────────────────────────────
    # CRUD 操作
    # ─────────────────────────────────────────────────────────────────────────

    def create_product(self, data: ProductCreate) -> CreateProductResult:
        """
        创建产品

        Args:
            data: 产品创建数据

        Returns:
            创建结果
        """
        try:
            logger.info(f"Creating product: {data.product_name or data.factory_number}")
            result = self._repository.create(data)

            return CreateProductResult(
                success=True,
                product_id=result.get("id"),
                data=result,
            )
        except Exception as e:
            logger.error(f"Failed to create product: {e}")
            return CreateProductResult(
                success=False,
                error=str(e),
            )

    def get_product(self, product_id: int) -> dict | None:
        """
        获取产品详情

        Args:
            product_id: 产品 ID

        Returns:
            产品数据，不存在返回 None
        """
        return self._repository.get_by_id(product_id)

    def update_product(self, product_id: int, data: ProductUpdate) -> UpdateProductResult:
        """
        更新产品

        Args:
            product_id: 产品 ID
            data: 更新数据

        Returns:
            更新结果
        """
        try:
            logger.info(f"Updating product: {product_id}")

            # 执行更新
            result = self._repository.update(product_id, data)

            if result is None:
                return UpdateProductResult(
                    success=False,
                    product_id=product_id,
                    not_found=True,
                )

            return UpdateProductResult(
                success=True,
                product_id=product_id,
                data=result,
            )
        except Exception as e:
            logger.error(f"Failed to update product {product_id}: {e}")
            return UpdateProductResult(
                success=False,
                product_id=product_id,
                error=str(e),
            )

    def delete_product(self, product_id: int) -> DeleteProductResult:
        """
        删除产品

        Args:
            product_id: 产品 ID

        Returns:
            删除结果
        """
        try:
            logger.info(f"Deleting product: {product_id}")

            # 先检查是否存在
            existing = self._repository.get_by_id(product_id)
            if not existing:
                return DeleteProductResult(
                    success=False,
                    product_id=product_id,
                    error="产品不存在",
                )

            self._repository.delete(product_id)

            return DeleteProductResult(
                success=True,
                product_id=product_id,
            )
        except Exception as e:
            logger.error(f"Failed to delete product {product_id}: {e}")
            return DeleteProductResult(
                success=False,
                product_id=product_id,
                error=str(e),
            )

    def batch_delete_products(self, product_ids: list[int]) -> dict:
        """
        批量删除产品

        Args:
            product_ids: 产品 ID 列表

        Returns:
            删除结果
        """
        try:
            logger.info(f"Batch deleting {len(product_ids)} products")

            deleted_count = self._repository.batch_delete(product_ids)

            return {
                "success": True,
                "deleted_count": deleted_count,
                "message": f"成功删除 {deleted_count} 条记录",
            }
        except Exception as e:
            logger.error(f"Failed to batch delete products: {e}")
            return {
                "success": False,
                "deleted_count": 0,
                "error": str(e),
                "message": "批量删除失败",
            }

    # ─────────────────────────────────────────────────────────────────────────
    # 查询操作
    # ─────────────────────────────────────────────────────────────────────────

    def list_products(self, query: ProductQuery) -> dict:
        """
        分页查询产品

        Args:
            query: 查询参数

        Returns:
            分页结果
        """
        try:
            result = self._repository.find_paginated(query)

            return {
                "success": True,
                "data": result.items,
                "total": result.total,
                "page": result.page,
                "pageSize": result.page_size,
                "totalPages": result.total_pages,
            }
        except Exception as e:
            logger.error(f"Failed to list products: {e}")
            return {
                "success": False,
                "data": [],
                "total": 0,
                "page": query.page,
                "pageSize": query.page_size,
                "totalPages": 0,
                "error": str(e),
            }

    def get_distinct_options(self) -> dict:
        """
        获取筛选选项（去重值）

        Returns:
            各字段的去重值
        """
        try:
            return {
                "success": True,
                "data": self._repository.get_distinct_values(),
            }
        except Exception as e:
            logger.error(f"Failed to get distinct options: {e}")
            return {
                "success": False,
                "data": {},
                "error": str(e),
            }

    def get_distinct_field(self, field: str) -> dict:
        """
        获取指定字段的去重值

        Args:
            field: 字段名

        Returns:
            指定字段的去重值
        """
        try:
            return {
                "success": True,
                "data": self._repository.get_distinct_field(field),
            }
        except Exception as e:
            logger.error(f"Failed to get distinct field '{field}': {e}")
            return {
                "success": False,
                "data": {},
                "error": str(e),
            }

    def get_statistics(self) -> dict:
        """
        获取产品统计信息

        Returns:
            统计数据
        """
        try:
            stats = self._repository.get_statistics()

            return {
                "success": True,
                "data": stats.model_dump(by_alias=True),
            }
        except Exception as e:
            logger.error(f"Failed to get statistics: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    # ─────────────────────────────────────────────────────────────────────────
    # 聚合查询
    # ─────────────────────────────────────────────────────────────────────────

    def get_aggregated_data(
        self,
        query: ProductQuery,
        group_by: str = "date",
    ) -> dict:
        """
        获取聚合数据（用于图表）

        Args:
            query: 查询参数
            group_by: 分组字段

        Returns:
            聚合结果
        """
        try:
            from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

            filter_obj = ProductFilter.from_query(query)
            result = self._repository.get_aggregated(filter_obj, group_by)

            return {
                "success": True,
                "data": result.data,
                "total_series": result.total_series,
                "total_points": result.total_points,
                "filters_applied": result.filters_applied,
            }
        except Exception as e:
            logger.error(f"Failed to get aggregated data: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    # ─────────────────────────────────────────────────────────────────────────
    # 导出功能
    # ─────────────────────────────────────────────────────────────────────────

    def export_products(
        self,
        query: ProductQuery,
        ids: list[int] | None = None,
    ) -> tuple[Iterator[bytes], str, int]:
        """
        导出产品数据为 CSV

        Args:
            query: 查询参数
            ids: 指定导出的 ID 列表

        Returns:
            (CSV 生成器, 文件名, 记录数)
        """
        from backend.src.apps.market_data.infrastructure.market.product_repository import ProductFilter

        filter_obj = ProductFilter.from_query(query)

        # 获取记录数
        record_count = self._repository.get_record_count(filter_obj)

        # 生成文件名
        filename = self._repository.get_export_filename(filter_obj, record_count)

        # 生成 CSV
        csv_generator = self._repository.generate_export_csv(
            filter=filter_obj,
            sort_by=query.sort_by,
            sort_order=query.sort_order,
            ids=ids,
        )

        return csv_generator, filename, record_count
