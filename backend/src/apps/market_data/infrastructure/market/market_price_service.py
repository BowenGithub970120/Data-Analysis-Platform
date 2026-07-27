"""综合价格数据 Service — 合并牧集数据与必孚数据。

负责：
- 产品/价格/宏观数据的 CRUD 操作
- DISTINCT 查询
- 分页查询与条件构建
"""

from __future__ import annotations

import logging
import re

from backend.core.helpers import build_multi_value_condition, get_sqlite_connection, row_to_dict
from backend.utils.db_path import get_db_path
from backend.utils.sql_helpers import validate_where_clause

logger = logging.getLogger(__name__)

# 统一数据库
DB_PATH = get_db_path("market_prices.db")

# 白名单：允许在动态 SQL 中使用的表名
_ALLOWED_TABLES = {"products", "prices", "mooket_macro_data"}

# 白名单：允许在动态 SQL 中使用的列名
_ALLOWED_FIELDS = {
    "sku_code",
    "data_source",
    "product_category",
    "origin",
    "feeding_mode",
    "product_name",
    "updated_at",
    "factory_code",
    "date",
    "supply_type",
    "price_type",
    "price",
    "currency_type",
    "grade",
    "spec",
    "warehouse",
    "quantity",
    "factor_name",
    "category_path",
    "metric_value",
    "unit",
    "id",
    "source",
}

# 排序白名单
VALID_PRODUCT_SORT_COLS = {
    "sku_code",
    "data_source",
    "product_category",
    "origin",
    "feeding_mode",
    "product_name",
    "updated_at",
}
VALID_PRICE_SORT_COLS = {
    "sku_code",
    "factory_code",
    "date",
    "supply_type",
    "price_type",
    "price",
    "currency_type",
    "grade",
    "product_category",
    "data_source",
    "spec",
    "warehouse",
    "quantity",
}
VALID_MACRO_SORT_COLS = {
    "factor_name",
    "category_path",
    "product_category",
    "date",
    "metric_value",
    "unit",
    "price_type",
    "change_value",
    "change_ratio",
    "updated_at",
    "source",
}


def validate_identifier(name: str, allowed: set[str] | None = None) -> str:
    """校验 SQL 标识符（表名/列名），防止注入。"""
    if allowed is not None:
        if name not in allowed:
            raise ValueError(f"Invalid identifier: {name!r}")
        return name
    if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", name):
        raise ValueError(f"Invalid identifier: {name!r}")
    return name


def _get_conn():
    return get_sqlite_connection(DB_PATH, "综合价格数据")


def _dict(row):
    return row_to_dict(row)


# ── 产品查询 ──────────────────────────────────────────────────────────────


def query_products(
    page: int = 1,
    page_size: int = 20,
    keyword: str | None = None,
    data_source: str | None = None,
    product_category: str | None = None,
    origin: str | None = None,
    feeding_mode: str | None = None,
    product_name: str | None = None,
    sku_code: str | None = None,
    sort_by: str | None = None,
    sort_order: str = "desc",
) -> dict:
    """分页查询产品列表"""
    conn = _get_conn()
    try:
        conditions, params = [], []

        if keyword:
            conditions.append(
                "(sku_code LIKE ? OR product_category LIKE ? OR origin LIKE ? OR feeding_mode LIKE ? OR product_name LIKE ?)"
            )
            kp = f"%{keyword}%"
            params.extend([kp, kp, kp, kp, kp])

        for col, val in [
            ("data_source", data_source),
            ("product_category", product_category),
            ("origin", origin),
            ("feeding_mode", feeding_mode),
            ("product_name", product_name),
            ("sku_code", sku_code),
        ]:
            cond, p = build_multi_value_condition(col, val)
            if cond:
                conditions.append(cond)
                params.extend(p)

        w = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        validate_where_clause(w)
        total = conn.execute("SELECT COUNT(*) FROM products " + w, params).fetchone()[0]

        order = "ORDER BY id DESC"
        if sort_by and sort_by in VALID_PRODUCT_SORT_COLS:
            order = f"ORDER BY {sort_by} {'ASC' if sort_order.lower() == 'asc' else 'DESC'}"

        offset = (page - 1) * page_size
        rows = conn.execute(
            "SELECT * FROM products " + w + " " + order + " LIMIT ? OFFSET ?", params + [page_size, offset]
        ).fetchall()

        return {
            "data": [_dict(r) for r in rows],
            "total": total,
            "page": page,
            "pageSize": page_size,
            "totalPages": (total + page_size - 1) // page_size,
        }
    finally:
        conn.close()


# ── 价格查询 ──────────────────────────────────────────────────────────────


def query_prices(
    page: int = 1,
    page_size: int = 20,
    keyword: str | None = None,
    data_source: str | None = None,
    sku_code: str | None = None,
    factory_code: str | None = None,
    origin: str | None = None,
    feeding_mode: str | None = None,
    product_category: str | None = None,
    product_name: str | None = None,
    supply_type: str | None = None,
    price_type: str | None = None,
    currency_type: str | None = None,
    grade: str | None = None,
    updated_at: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    sort_by: str | None = None,
    sort_order: str = "desc",
) -> dict:
    """分页查询价格列表（关联 products 表）"""
    conn = _get_conn()
    try:
        conditions, params = [], []

        if keyword:
            conditions.append(
                "(p.sku_code LIKE ? OR p.factory_code LIKE ? OR pr.origin LIKE ? OR pr.product_name LIKE ?)"
            )
            kp = f"%{keyword}%"
            params.extend([kp, kp, kp, kp])

        for col, val in [
            ("pr.data_source", data_source),
            ("p.sku_code", sku_code),
            ("p.factory_code", factory_code),
            ("pr.origin", origin),
            ("pr.feeding_mode", feeding_mode),
            ("pr.product_category", product_category),
            ("pr.product_name", product_name),
            ("p.supply_type", supply_type),
            ("p.price_type", price_type),
            ("p.currency_type", currency_type),
            ("p.grade", grade),
            ("p.date", updated_at),
        ]:
            cond, p = build_multi_value_condition(col, val)
            if cond:
                conditions.append(cond)
                params.extend(p)

        if start_date:
            conditions.append("p.date >= ?")
            params.append(start_date)
        if end_date:
            conditions.append("p.date <= ?")
            params.append(end_date)

        w = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        validate_where_clause(w)

        join_sql = "FROM prices p LEFT JOIN products pr ON p.sku_code = pr.sku_code"
        total = conn.execute("SELECT COUNT(*) " + join_sql + " " + w, params).fetchone()[0]

        order = "ORDER BY p.date DESC, p.id DESC"
        if sort_by and sort_by in VALID_PRICE_SORT_COLS:
            prefix = (
                "pr."
                if sort_by in ("product_category", "origin", "feeding_mode", "product_name", "data_source")
                else "p."
            )
            order = f"ORDER BY {prefix}{sort_by} {'ASC' if sort_order.lower() == 'asc' else 'DESC'}"

        offset = (page - 1) * page_size
        select_cols = """
            p.id, p.sku_code, p.factory_code, p.date, p.supply_type, p.price_type, p.price,
            p.currency_type, p.grade,
            p.spec, p.warehouse, p.quantity,
            pr.data_source, pr.product_category, pr.origin, pr.feeding_mode, pr.product_name
        """
        rows = conn.execute(
            "SELECT " + select_cols + " " + join_sql + " " + w + " " + order + " LIMIT ? OFFSET ?",
            params + [page_size, offset],
        ).fetchall()

        return {
            "data": [_dict(r) for r in rows],
            "total": total,
            "page": page,
            "pageSize": page_size,
            "totalPages": (total + page_size - 1) // page_size,
        }
    finally:
        conn.close()


def delete_price(price_id: int) -> None:
    conn = _get_conn()
    try:
        conn.execute("DELETE FROM prices WHERE id=?", [price_id])
        conn.commit()
    finally:
        conn.close()


def batch_delete_prices(ids: list[int]) -> None:
    if not ids:
        return
    conn = _get_conn()
    try:
        placeholders = ",".join(["?"] * len(ids))
        conn.execute("DELETE FROM prices WHERE id IN (" + placeholders + ")", ids)
        conn.commit()
    finally:
        conn.close()


# ── 宏观数据 ──────────────────────────────────────────────────────────────


def query_macro_data(
    page: int = 1,
    page_size: int = 20,
    keyword: str | None = None,
    factor_name: str | None = None,
    category_path: str | None = None,
    product_category: str | None = None,
    unit: str | None = None,
    price_type: str | None = None,
    date: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    sort_by: str | None = None,
    sort_order: str = "desc",
) -> dict:
    conn = _get_conn()
    try:
        conditions, params = [], []

        if keyword:
            conditions.append("(factor_name LIKE ? OR category_path LIKE ? OR product_category LIKE ?)")
            kp = f"%{keyword}%"
            params.extend([kp, kp, kp])

        for col, val in [
            ("factor_name", factor_name),
            ("category_path", category_path),
            ("product_category", product_category),
            ("unit", unit),
            ("price_type", price_type),
            ("date", date),
        ]:
            cond, p = build_multi_value_condition(col, val)
            if cond:
                conditions.append(cond)
                params.extend(p)

        if start_date:
            conditions.append("date >= ?")
            params.append(start_date)
        if end_date:
            conditions.append("date <= ?")
            params.append(end_date)

        w = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        validate_where_clause(w)

        total = conn.execute("SELECT COUNT(*) FROM mooket_macro_data " + w, params).fetchone()[0]

        order = "ORDER BY date DESC, id DESC"
        if sort_by and sort_by in VALID_MACRO_SORT_COLS:
            order = f"ORDER BY {sort_by} {'ASC' if sort_order.lower() == 'asc' else 'DESC'}"

        offset = (page - 1) * page_size
        rows = conn.execute(
            "SELECT * FROM mooket_macro_data " + w + " " + order + " LIMIT ? OFFSET ?", params + [page_size, offset]
        ).fetchall()

        return {
            "data": [_dict(r) for r in rows],
            "total": total,
            "page": page,
            "pageSize": page_size,
            "totalPages": (total + page_size - 1) // page_size,
        }
    finally:
        conn.close()


def delete_macro(macro_id: int) -> None:
    conn = _get_conn()
    try:
        conn.execute("DELETE FROM mooket_macro_data WHERE id=?", [macro_id])
        conn.commit()
    finally:
        conn.close()


def batch_delete_macro(ids: list[int]) -> None:
    if not ids:
        return
    conn = _get_conn()
    try:
        placeholders = ",".join(["?"] * len(ids))
        conn.execute("DELETE FROM mooket_macro_data WHERE id IN (" + placeholders + ")", ids)
        conn.commit()
    finally:
        conn.close()


def delete_all_macro(confirm: str) -> None:
    if confirm != "YES":
        raise ValueError("Missing confirm=YES")
    conn = _get_conn()
    try:
        conn.execute("DELETE FROM mooket_macro_data")
        conn.commit()
    finally:
        conn.close()


# ── 筛选项 ────────────────────────────────────────────────────────────────


def get_distinct_all() -> dict:
    """获取所有筛选项（产品、价格、宏观数据）"""
    conn = _get_conn()
    try:
        res = {}

        # Products
        for col in ["data_source", "product_category", "origin", "feeding_mode", "product_name"]:
            rows = conn.execute(
                "SELECT DISTINCT " + col + " FROM products WHERE " + col + " IS NOT NULL AND " + col + " != ''"
            ).fetchall()
            res[col] = [r[0] for r in rows]

        # Prices
        for col in ["factory_code", "supply_type", "price_type", "currency_type", "grade"]:
            rows = conn.execute(
                "SELECT DISTINCT " + col + " FROM prices WHERE " + col + " IS NOT NULL AND " + col + " != ''"
            ).fetchall()
            res[col] = [r[0] for r in rows]

        # Macro
        for col in ["factor_name", "category_path", "product_category", "unit", "price_type"]:
            rows = conn.execute(
                "SELECT DISTINCT " + col + " FROM mooket_macro_data WHERE " + col + " IS NOT NULL AND " + col + " != ''"
            ).fetchall()
            res[f"macro{col.replace('_', ' ').title().replace(' ', '')}"] = [r[0] for r in rows]

        return res
    finally:
        conn.close()
