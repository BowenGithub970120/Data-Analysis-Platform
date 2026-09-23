"""
Product Repository - 产品仓储层

负责产品数据的 CRUD 操作，支持 SQLite 数据源。
未来可扩展为 PostgreSQL + SQLAlchemy 实现。

设计原则：
1. 单一职责：只负责数据访问
2. 依赖倒置：通过抽象接口隔离具体数据库实现
3. 可测试性：可使用内存数据库进行单元测试
"""

import csv
import io
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from backend.src.shared.common.db_path import get_db_path
from backend.src.shared.core.helpers import build_multi_value_condition, get_sqlite_connection, row_to_dict
from backend.src.shared.schemas.market import (
    AggregatedResponse,
    ProductCreate,
    ProductQuery,
    ProductStatistics,
    ProductUpdate,
)

logger = logging.getLogger(__name__)


@dataclass
class ProductFilter:
    """产品查询过滤器"""

    keyword: str | None = None
    product_name: str | None = None
    factory_number: str | None = None
    category: str | None = None
    supply_type: str | None = None
    location: str | None = None
    warehouse: str | None = None
    price_min: float | None = None
    price_max: float | None = None
    quantity_min: float | None = None
    quantity_max: float | None = None
    start_date: str | None = None
    end_date: str | None = None

    @classmethod
    def from_query(cls, query: ProductQuery) -> "ProductFilter":
        """从查询模型构建过滤器"""
        return cls(
            keyword=query.keyword,
            product_name=query.product_name,
            factory_number=query.factory_number,
            category=query.category,
            supply_type=query.supply_type,
            location=query.location,
            warehouse=query.warehouse,
            price_min=query.price_min,
            price_max=query.price_max,
            quantity_min=query.quantity_min,
            quantity_max=query.quantity_max,
            start_date=query.start_date,
            end_date=query.end_date,
        )


@dataclass
class PaginatedResult:
    """分页结果"""

    items: list[dict]
    total: int
    page: int
    page_size: int
    total_pages: int


class ProductRepository:
    """
    产品仓储类

    负责所有产品数据的持久化操作，包括：
    - CRUD 操作
    - 分页查询
    - 聚合统计
    - 导出功能
    """

    # 允许排序的列白名单
    VALID_SORT_COLS = {"厂号", "产品名称", "产品分类", "供货类型", "产地", "价格_元_吨", "数量_吨", "仓库", "更新时间"}

    # 聚合支持的分组类型
    VALID_GROUP_BY = {"date", "factory", "product", "all"}

    def __init__(self, db_path: str | None = None):
        """
        初始化仓储

        Args:
            db_path: 数据库路径，默认使用配置路径
        """
        self._db_path = db_path or get_db_path("roujiaosuo_products.db")
        logger.debug(f"ProductRepository initialized with db_path: {self._db_path}")

    @contextmanager
    def _get_connection(self, db_name: str = "市场数据"):
        """获取数据库连接的上下文管理器"""
        conn = get_sqlite_connection(self._db_path, db_name)
        try:
            yield conn
        finally:
            conn.close()

    # ─────────────────────────────────────────────────────────────────────────
    # 基础 CRUD 操作
    # ─────────────────────────────────────────────────────────────────────────

    def get_by_id(self, product_id: int) -> dict | None:
        """根据 ID 获取产品"""
        with self._get_connection() as conn:
            row = conn.execute("SELECT * FROM products WHERE id=?", [product_id]).fetchone()
            return row_to_dict(row) if row else None

    def create(self, data: ProductCreate) -> dict:
        """
        创建产品

        Args:
            data: 产品创建数据

        Returns:
            创建后的产品数据（包含 ID）
        """
        with self._get_connection() as conn:
            d = data.model_dump(by_alias=True, exclude_none=True)
            cur = conn.execute(
                """INSERT INTO products
                (厂号,产品名称,产品分类,供货类型,产地,价格,价格单位,价格_元_吨,
                 数量,数量单位,数量_吨,仓库,更新时间,链接,爬取时间)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                [
                    d.get("厂号"),
                    d.get("产品名称"),
                    d.get("产品分类"),
                    d.get("供货类型"),
                    d.get("产地"),
                    d.get("价格"),
                    d.get("价格单位"),
                    d.get("价格_元_吨"),
                    d.get("数量"),
                    d.get("数量单位"),
                    d.get("数量_吨"),
                    d.get("仓库"),
                    d.get("更新时间"),
                    d.get("链接"),
                    d.get("爬取时间"),
                ],
            )
            conn.commit()
            return {"id": cur.lastrowid, **d}

    def update(self, product_id: int, data: ProductUpdate) -> dict | None:
        """
        更新产品

        Args:
            product_id: 产品 ID
            data: 更新数据

        Returns:
            更新后的产品数据，不存在则返回 None
        """
        # 先检查是否存在
        existing = self.get_by_id(product_id)
        if not existing:
            return None

        with self._get_connection() as conn:
            d = data.model_dump(by_alias=True, exclude_none=True)
            conn.execute(
                """UPDATE products SET
                厂号=?,产品名称=?,产品分类=?,供货类型=?,产地=?,
                价格=?,价格单位=?,价格_元_吨=?,数量=?,数量单位=?,
                数量_吨=?,仓库=?,更新时间=?,链接=?
                WHERE id=?""",
                [
                    d.get("厂号"),
                    d.get("产品名称"),
                    d.get("产品分类"),
                    d.get("供货类型"),
                    d.get("产地"),
                    d.get("价格"),
                    d.get("价格单位"),
                    d.get("价格_元_吨"),
                    d.get("数量"),
                    d.get("数量单位"),
                    d.get("数量_吨"),
                    d.get("仓库"),
                    d.get("更新时间"),
                    d.get("链接"),
                    product_id,
                ],
            )
            conn.commit()
            return {"id": product_id, **d}

    def delete(self, product_id: int) -> bool:
        """
        删除产品

        Returns:
            是否删除成功
        """
        with self._get_connection() as conn:
            conn.execute("DELETE FROM products WHERE id=?", [product_id])
            conn.commit()
            return True

    def batch_delete(self, product_ids: list[int]) -> int:
        """
        批量删除产品

        Returns:
            删除的记录数
        """
        if not product_ids:
            return 0

        with self._get_connection() as conn:
            placeholders = ",".join(["?"] * len(product_ids))
            conn.execute(f"DELETE FROM products WHERE id IN ({placeholders})", product_ids)
            conn.commit()
            return len(product_ids)

    # ─────────────────────────────────────────────────────────────────────────
    # 查询操作
    # ─────────────────────────────────────────────────────────────────────────

    def _build_conditions(self, filter: ProductFilter) -> tuple[list[str], list[Any]]:
        """
        构建 WHERE 条件

        Returns:
            (conditions_list, params_list)
        """
        conditions, params = [], []

        # 关键词搜索
        if filter.keyword:
            conditions.append("(产品名称 LIKE ? OR 厂号 LIKE ? OR 产地 LIKE ?)")
            kp = f"%{filter.keyword}%"
            params.extend([kp, kp, kp])

        # 精确筛选
        for col, val in [
            ("产品名称", filter.product_name),
            ("厂号", filter.factory_number),
            ("产品分类", filter.category),
            ("供货类型", filter.supply_type),
            ("产地", filter.location),
            ("仓库", filter.warehouse),
        ]:
            cond, p = build_multi_value_condition(col, val)
            if cond:
                conditions.append(cond)
                params.extend(p)

        # 日期范围
        if filter.start_date:
            conditions.append("更新时间 >= ?")
            params.append(filter.start_date)
        if filter.end_date:
            conditions.append("更新时间 <= ?")
            end_date = filter.end_date
            if len(end_date) == 10:  # YYYY-MM-DD
                end_date += " 23:59:59"
            params.append(end_date)

        # 价格范围
        if filter.price_min is not None:
            conditions.append("价格_元_吨 >= ?")
            params.append(filter.price_min)
        if filter.price_max is not None:
            conditions.append("价格_元_吨 <= ?")
            params.append(filter.price_max)

        # 数量范围
        if filter.quantity_min is not None:
            conditions.append("数量_吨 >= ?")
            params.append(filter.quantity_min)
        if filter.quantity_max is not None:
            conditions.append("数量_吨 <= ?")
            params.append(filter.quantity_max)

        return conditions, params

    def find_paginated(
        self,
        query: ProductQuery,
    ) -> PaginatedResult:
        """
        分页查询产品

        Args:
            query: 查询参数

        Returns:
            分页结果
        """
        filter = ProductFilter.from_query(query)
        conditions, params = self._build_conditions(filter)

        # 构建 WHERE 子句
        where_clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""

        with self._get_connection() as conn:
            # 统计总数
            total = conn.execute(f"SELECT COUNT(*) FROM products {where_clause}", params).fetchone()[0]

            # 排序
            order = "ORDER BY id DESC"
            if query.sort_by and query.sort_by in self.VALID_SORT_COLS:
                order = f"ORDER BY {query.sort_by} {'ASC' if query.sort_order.lower() == 'asc' else 'DESC'}"

            # 分页查询
            offset = (query.page - 1) * query.page_size
            rows = conn.execute(
                f"SELECT * FROM products {where_clause} {order} LIMIT ? OFFSET ?", params + [query.page_size, offset]
            ).fetchall()

            items = [row_to_dict(r) for r in rows]
            total_pages = (total + query.page_size - 1) // query.page_size

            return PaginatedResult(
                items=items,
                total=total,
                page=query.page,
                page_size=query.page_size,
                total_pages=total_pages,
            )

    def get_distinct_values(self) -> dict[str, list[str]]:
        """获取所有可筛选字段的去重值"""
        with self._get_connection() as conn:
            results = {}
            fields = ["厂号", "产品名称", "产品分类", "供货类型", "产地", "仓库"]

            for field in fields:
                rows = conn.execute(
                    f"SELECT DISTINCT {field} FROM products "
                    f"WHERE {field} IS NOT NULL AND TRIM({field}) != '' "
                    f"AND TRIM({field}) != '-' AND TRIM({field}) != '/' "
                    f"ORDER BY {field}"
                ).fetchall()
                results[field] = [r[0] for r in rows]

            return results

    def get_distinct_field(self, field: str) -> dict[str, Any]:
        """获取指定字段的去重值"""
        allowed_fields = {"厂号", "产品名称", "产品分类", "供货类型", "产地", "仓库"}
        if field not in allowed_fields:
            return {"values": [], "field": field}
        with self._get_connection() as conn:
            rows = conn.execute(
                f"SELECT DISTINCT {field} FROM products "
                f"WHERE {field} IS NOT NULL AND TRIM({field}) != '' "
                f"AND TRIM({field}) != '-' AND TRIM({field}) != '/' "
                f"ORDER BY {field}"
            ).fetchall()
            return {"values": [r[0] for r in rows], "field": field}

    def get_statistics(self) -> ProductStatistics:
        """获取产品统计信息"""
        with self._get_connection() as conn:
            total = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
            categories = conn.execute("SELECT COUNT(DISTINCT 产品分类) FROM products").fetchone()[0]
            locations = conn.execute("SELECT COUNT(DISTINCT 产地) FROM products").fetchone()[0]
            warehouses = conn.execute("SELECT COUNT(DISTINCT 仓库) FROM products").fetchone()[0]

            return ProductStatistics(
                totalCount=total,
                categoryCount=categories,
                locationCount=locations,
                warehouseCount=warehouses,
            )

    # ─────────────────────────────────────────────────────────────────────────
    # 聚合查询
    # ─────────────────────────────────────────────────────────────────────────

    def get_aggregated(
        self,
        filter: ProductFilter,
        group_by: str = "date",
    ) -> AggregatedResponse:
        """
        获取聚合数据（用于图表展示）

        Args:
            filter: 查询过滤器
            group_by: 分组字段 (date/factory/product/all)
        """
        conditions, params = self._build_conditions(filter)
        where_clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""

        # 验证 group_by
        if group_by not in self.VALID_GROUP_BY:
            group_by = "date"

        with self._get_connection() as conn:
            # 根据 group_by 构建聚合查询
            if group_by == "date":
                sql = f"""
                    SELECT
                        strftime('%Y-%m-%d', 更新时间) as date,
                        AVG(价格_元_吨) as avg_price,
                        SUM(数量_吨) as total_quantity,
                        COUNT(*) as record_count
                    FROM products
                    {where_clause}
                    GROUP BY date
                    ORDER BY date
                """
            elif group_by == "factory":
                sql = f"""
                    SELECT
                        COALESCE(厂号, '(空白)') as label,
                        strftime('%Y-%m-%d', 更新时间) as date,
                        AVG(价格_元_吨) as avg_price,
                        SUM(数量_吨) as total_quantity,
                        COUNT(*) as record_count
                    FROM products
                    {where_clause}
                    GROUP BY COALESCE(厂号, '(空白)'), date
                    ORDER BY date
                """
            elif group_by == "product":
                sql = f"""
                    SELECT
                        COALESCE(产品名称, '(空白)') as label,
                        strftime('%Y-%m-%d', 更新时间) as date,
                        AVG(价格_元_吨) as avg_price,
                        SUM(数量_吨) as total_quantity,
                        COUNT(*) as record_count
                    FROM products
                    {where_clause}
                    GROUP BY COALESCE(产品名称, '(空白)'), date
                    ORDER BY date
                """
            else:  # all
                sql = f"""
                    SELECT
                        '全部' as label,
                        strftime('%Y-%m-%d', 更新时间) as date,
                        AVG(价格_元_吨) as avg_price,
                        SUM(数量_吨) as total_quantity,
                        COUNT(*) as record_count
                    FROM products
                    {where_clause}
                    GROUP BY date
                    ORDER BY date
                """

            rows = conn.execute(sql, params).fetchall()

            # 构建响应数据
            series_map = {}
            for row in rows:
                if group_by == "date":
                    # row[0] = date, row[1] = avg_price, row[2] = total_qty, row[3] = count
                    label = "全部"
                    date = row[0]
                    avg_price = row[1]
                    total_qty = row[2]
                    count = row[3]
                elif group_by == "all":
                    # row[0] = label ('全部'), row[1] = date, row[2] = avg_price, row[3] = total_qty, row[4] = count
                    label = "全部"
                    date = row[1]
                    avg_price = row[2]
                    total_qty = row[3]
                    count = row[4]
                elif group_by in ("factory", "product"):
                    # row[0] = label, row[1] = date, row[2] = avg_price, row[3] = total_qty, row[4] = count
                    label = row[0]
                    date = row[1]
                    avg_price = row[2]
                    total_qty = row[3]
                    count = row[4]
                else:
                    # fallback to date format
                    label = "全部"
                    date = row[0]
                    avg_price = row[1]
                    total_qty = row[2]
                    count = row[3]

                if label not in series_map:
                    series_map[label] = []

                series_map[label].append(
                    {
                        "date": date,
                        "avg_price": round(avg_price, 2) if avg_price else None,
                        "total_quantity": round(total_qty, 2) if total_qty else None,
                        "record_count": count,
                    }
                )

            return AggregatedResponse(
                data=series_map,
                total_series=len(series_map),
                total_points=sum(len(v) for v in series_map.values()),
                filters_applied={
                    "startDate": filter.start_date,
                    "endDate": filter.end_date,
                    "groupBy": group_by,
                },
            )

    # ─────────────────────────────────────────────────────────────────────────
    # 导出功能
    # ─────────────────────────────────────────────────────────────────────────

    def _format_csv_row(self, row_data: list) -> bytes:
        """格式化 CSV 行"""
        output = io.StringIO()
        writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)
        writer.writerow(row_data)
        return output.getvalue().strip().encode("utf-8")

    def generate_export_csv(
        self,
        filter: ProductFilter,
        sort_by: str | None = None,
        sort_order: str = "desc",
        ids: list[int] | None = None,
    ) -> Iterator[bytes]:
        """
        生成导出 CSV 的迭代器（流式生成）

        Args:
            filter: 查询过滤器
            sort_by: 排序字段
            sort_order: 排序方向
            ids: 指定导出的 ID 列表
        """
        conditions, params = self._build_conditions(filter)

        # 处理 ID 筛选
        ids_filter = None
        ids_params = None
        if ids:
            ids_filter = ",".join(["?" for _ in ids])
            ids_params = ids

        # 构建 WHERE 子句
        where_parts = conditions.copy()
        where_params = params.copy()

        if ids_filter and ids_params:
            where_parts.append(f"id IN ({ids_filter})")
            where_params.extend(ids_params)

        where_clause = "WHERE " + " AND ".join(where_parts) if where_parts else ""

        # 排序
        order = "ORDER BY id DESC"
        if sort_by and sort_by in self.VALID_SORT_COLS:
            order = f"ORDER BY {sort_by} {'ASC' if sort_order.lower() == 'asc' else 'DESC'}"

        with self._get_connection() as conn:
            # BOM for Excel compatibility
            yield b"\xef\xbb\xbf"

            # CSV 列头
            headers = [
                "序号",
                "厂号",
                "部位",
                "产品分类",
                "供货类型",
                "产地",
                "价格_元_吨",
                "数量_吨",
                "仓库",
                "更新时间",
            ]
            yield self._format_csv_row(headers) + b"\n"

            # 分批查询
            batch_size = 1000
            offset = 0
            index = 0

            while True:
                query = f"SELECT * FROM products {where_clause} {order} LIMIT ? OFFSET ?"
                rows = conn.execute(query, where_params + [batch_size, offset]).fetchall()

                if not rows:
                    break

                for row in rows:
                    index += 1
                    data = row_to_dict(row)

                    price = data.get("价格_元_吨")
                    quantity = data.get("数量_吨")
                    update_time = data.get("更新时间")

                    # 格式化更新时间
                    if update_time:
                        update_time_str = str(update_time)[:10] if update_time else ""
                    else:
                        update_time_str = "-"

                    row_data = [
                        str(index),
                        data.get("厂号") or "-",
                        data.get("产品名称") or "-",
                        data.get("产品分类") or "-",
                        data.get("供货类型") or "-",
                        data.get("产地") or "-",
                        f"{price:.2f}" if price is not None else "-",
                        f"{quantity:.2f}" if quantity is not None else "-",
                        data.get("仓库") or "-",
                        update_time_str,
                    ]

                    yield self._format_csv_row(row_data) + b"\n"

                offset += batch_size

    def get_export_filename(self, filter: ProductFilter, record_count: int) -> str:
        """生成导出文件名"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"肉交所数据_{timestamp}_{record_count}条.csv"

    def get_record_count(self, filter: ProductFilter) -> int:
        """获取符合条件的记录数"""
        conditions, params = self._build_conditions(filter)
        where_clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""

        with self._get_connection() as conn:
            result = conn.execute(f"SELECT COUNT(*) FROM products {where_clause}", params).fetchone()[0]
            return result
