"""牧集数据 Service — 从 mooket_data_router.py 提取的业务逻辑层。

负责：
- 产品/价格/宏观数据的 CRUD 操作
- DISTINCT 查询
- 分页查询与条件构建

Router 层只保留：参数校验 → 调用 service → 返回结果
"""

from __future__ import annotations

import logging
import re

from backend.core.helpers import build_multi_value_condition, get_sqlite_connection, row_to_dict
from backend.crawlers.mooket_macro_data import ensure_macro_table
from backend.utils.db_path import get_db_path
from backend.utils.sql_helpers import validate_where_clause

logger = logging.getLogger(__name__)

# 合并后的单一数据库
DB_PATH = get_db_path("mooket_products.db")

# 宏观数据表是否已确保创建（会话级缓存，避免每次查询都开连接检查）
_macro_table_ensured = False

# 白名单：允许在动态 SQL 中使用的表名
_ALLOWED_TABLES = {"products", "prices", "mooket_macro_data"}

# 白名单：允许在动态 SQL 中使用的列名
_ALLOWED_FIELDS = {
    "sku_code",
    "product_category",
    "origin",
    "feeding_mode",
    "product_name",
    "updated_at",
    "factory_code",
    "date",
    "price_type",
    "spot_price",
    "change_value",
    "change_ratio",
    "compare_date",
    "created_at",
    "factor_name",
    "category_path",
    "metric_value",
    "unit",
    "id",
}

# 排序白名单
VALID_PRODUCT_SORT_COLS = {
    "sku_code",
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
    "price_type",
    "spot_price",
    "change_value",
    "change_ratio",
    "compare_date",
    "created_at",
    "product_category",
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
}


def validate_identifier(name: str, allowed: set[str] | None = None) -> str:
    """校验 SQL 标识符（表名/列名），防止注入。

    如果提供了 allowed 白名单，则严格匹配；否则用正则兜底。
    """
    if allowed is not None:
        if name not in allowed:
            raise ValueError(f"Invalid identifier: {name!r}")
        return name
    if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", name):
        raise ValueError(f"Invalid identifier: {name!r}")
    return name


def _get_conn():
    return get_sqlite_connection(DB_PATH, "牧集数据")


def _dict(row):
    return row_to_dict(row)


def _has_column(conn, table: str, column: str) -> bool:
    validate_identifier(table, _ALLOWED_TABLES)
    validate_identifier(column, _ALLOWED_FIELDS)
    cols = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return any(c[1] == column for c in cols)


# ── 产品查询 ──────────────────────────────────────────────────────────────


def query_products(
    page: int = 1,
    page_size: int = 20,
    keyword: str | None = None,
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
        total = conn.execute(f"SELECT COUNT(*) FROM products {w}", params).fetchone()[0]

        order = "ORDER BY id DESC"
        if sort_by and sort_by in VALID_PRODUCT_SORT_COLS:
            order = f"ORDER BY {sort_by} {'ASC' if sort_order.lower() == 'asc' else 'DESC'}"

        offset = (page - 1) * page_size
        rows = conn.execute(
            f"SELECT * FROM products {w} {order} LIMIT ? OFFSET ?", params + [page_size, offset]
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
    sku_code: str | None = None,
    factory_code: str | None = None,
    origin: str | None = None,
    feeding_mode: str | None = None,
    product_category: str | None = None,
    product_name: str | None = None,
    part: str | None = None,
    price_type: str | None = None,
    supply_type: str | None = None,
    currency_type: str | None = None,
    updated_at: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    sort_by: str | None = None,
    sort_order: str = "desc",
) -> dict:
    """分页查询价格列表"""
    conn = _get_conn()
    try:
        has_product_category = _has_column(conn, "products", "product_category")
        has_origin = _has_column(conn, "products", "origin")
        has_feeding_mode = _has_column(conn, "products", "feeding_mode")
        has_product_name = _has_column(conn, "products", "product_name")

        conditions, params = [], []

        if keyword:
            keyword_fields = ["p.sku_code", "p.factory_code", "p.price_type"]
            if has_product_name:
                keyword_fields.append("pr.product_name")
            if has_origin:
                keyword_fields.append("pr.origin")
            if has_product_category:
                keyword_fields.append("pr.product_category")
            conditions.append("(" + " OR ".join(f"{field} LIKE ?" for field in keyword_fields) + ")")
            kp = f"%{keyword}%"
            params.extend([kp] * len(keyword_fields))

        category_expr = "pr.product_category" if has_product_category else "''"
        category_select = (
            "pr.product_category AS product_category" if has_product_category else "'' AS product_category"
        )
        origin_select = "pr.origin" if has_origin else "'' AS origin"
        feeding_mode_select = "pr.feeding_mode" if has_feeding_mode else "'' AS feeding_mode"
        product_name_select = "pr.product_name" if has_product_name else "'' AS product_name"

        filter_mappings = [("p.sku_code", sku_code), ("p.factory_code", factory_code)]
        if has_origin:
            filter_mappings.append(("pr.origin", origin))
        if has_feeding_mode:
            filter_mappings.append(("pr.feeding_mode", feeding_mode))
        if has_product_name:
            filter_mappings.append(("pr.product_name", product_name or part))

        for col, val in filter_mappings:
            cond, p = build_multi_value_condition(col, val)
            if cond:
                conditions.append(cond)
                params.extend(p)

        if has_product_category:
            cond, p = build_multi_value_condition(category_expr, product_category)
            if cond:
                conditions.append(cond)
                params.extend(p)

        cond, p = build_multi_value_condition("p.price_type", price_type)
        if cond:
            conditions.append(cond)
            params.extend(p)

        cond, p = build_multi_value_condition("substr(p.date, 1, 10)", updated_at)
        if cond:
            conditions.append(cond)
            params.extend(p)

        if start_date:
            conditions.append("p.created_at >= ?")
            params.append(start_date)
        if end_date:
            conditions.append("p.created_at <= ?")
            end_date_val = end_date
            if len(end_date_val) == 10:  # YYYY-MM-DD
                end_date_val += " 23:59:59"
            params.append(end_date_val)

        w = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        validate_where_clause(w)

        total = conn.execute(
            f"""
            SELECT COUNT(*)
            FROM prices p
            LEFT JOIN products pr ON p.sku_code = pr.sku_code
            {w}
            """,
            params,
        ).fetchone()[0]

        order = "ORDER BY p.id DESC"
        if sort_by and sort_by in VALID_PRICE_SORT_COLS:
            if sort_by == "product_category":
                order = f"ORDER BY {category_expr} {'ASC' if sort_order.lower() == 'asc' else 'DESC'}"
            else:
                order = f"ORDER BY p.{sort_by} {'ASC' if sort_order.lower() == 'asc' else 'DESC'}"

        offset = (page - 1) * page_size
        rows = conn.execute(
            f"""
            SELECT
              p.*,
              '现货' AS supply_type,
              {category_select},
              {origin_select},
              {feeding_mode_select},
              {product_name_select}
            FROM prices p
            LEFT JOIN products pr ON p.sku_code = pr.sku_code
            {w}
            {order}
            LIMIT ? OFFSET ?
            """,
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


# ── 删除操作 ──────────────────────────────────────────────────────────────


def batch_delete_prices(ids: list[int]) -> None:
    """批量删除价格记录"""
    conn = _get_conn()
    try:
        placeholders = ",".join(["?"] * len(ids))
        conn.execute(f"DELETE FROM prices WHERE id IN ({placeholders})", ids)
        conn.commit()
    finally:
        conn.close()


def delete_price(price_id: int) -> None:
    """删除单条价格记录"""
    conn = _get_conn()
    try:
        conn.execute("DELETE FROM prices WHERE id=?", [price_id])
        conn.commit()
    finally:
        conn.close()


def delete_all_macro(confirm: str) -> None:
    """清空全部宏观数据"""
    if confirm != "YES":
        raise ValueError("Missing confirm=YES")
    conn = _get_conn()
    try:
        conn.execute("DELETE FROM mooket_macro_data")
        conn.commit()
    finally:
        conn.close()


def delete_macro(macro_id: int) -> None:
    """删除单条宏观数据"""
    conn = _get_conn()
    try:
        conn.execute("DELETE FROM mooket_macro_data WHERE id=?", [macro_id])
        conn.commit()
    finally:
        conn.close()


def batch_delete_macro(ids: list[int]) -> None:
    """批量删除宏观数据"""
    global _macro_table_ensured
    if not _macro_table_ensured:
        ensure_macro_table()
        _macro_table_ensured = True
    conn = _get_conn()
    try:
        placeholders = ",".join(["?"] * len(ids))
        conn.execute(f"DELETE FROM mooket_macro_data WHERE id IN ({placeholders})", ids)
        conn.commit()
    finally:
        conn.close()


# ── DISTINCT 查询 ─────────────────────────────────────────────────────────


def get_distinct_all() -> dict:
    """获取所有字段的去重值"""
    global _macro_table_ensured
    conn = _get_conn()
    try:
        if not _macro_table_ensured:
            ensure_macro_table()
            _macro_table_ensured = True
        results = {}

        product_fields = ["origin", "feeding_mode", "product_name", "sku_code"]
        if _has_column(conn, "products", "product_category"):
            product_fields = ["product_category", *product_fields]
        for field in product_fields:
            validate_identifier(field, _ALLOWED_FIELDS)
            rows = conn.execute(
                f"SELECT DISTINCT {field} FROM products "
                f"WHERE {field} IS NOT NULL AND TRIM({field}) != '' "
                f"AND TRIM({field}) != '-' ORDER BY {field}"
            ).fetchall()
            results[field] = [r[0] for r in rows]

        if "product_category" in results:
            results["product_category"] = [r for r in results["product_category"] if r]
        else:
            results["product_category"] = []

        price_fields = ["factory_code", "price_type", "date"]
        for field in price_fields:
            validate_identifier(field, _ALLOWED_FIELDS)
            rows = conn.execute(
                f"SELECT DISTINCT {field} FROM prices "
                f"WHERE {field} IS NOT NULL AND TRIM({field}) != '' "
                f"AND TRIM({field}) != '-' ORDER BY {field}"
            ).fetchall()
            results[field] = [r[0] for r in rows]

        macro_fields = {
            "macro_factor_name": "factor_name",
            "macro_category_path": "category_path",
            "macro_unit": "unit",
            "macro_date": "date",
            "macro_price_type": "price_type",
        }
        for key, field in macro_fields.items():
            validate_identifier(field, _ALLOWED_FIELDS)
            rows = conn.execute(
                f"SELECT DISTINCT {field} FROM mooket_macro_data "
                f"WHERE {field} IS NOT NULL AND TRIM({field}) != '' "
                f"AND TRIM({field}) != '-' ORDER BY {field}"
            ).fetchall()
            results[key] = [r[0] for r in rows]

        results["supply_type"] = ["现货"]
        results["currency_type"] = ["CNY"]

        return results
    finally:
        conn.close()


# ── 宏观数据查询 ──────────────────────────────────────────────────────────


# 宏观数据实际需要的列（避免 SELECT * 拖回无用字段）
# 注意：sku_code/factory_code/spot_price/supply_type 是旧版表中不存在的列，
# 使用 NULL AS 兜底以兼容未迁移的旧数据库，实际值在 Python 层补齐。
_MACRO_QUERY_COLUMNS = (
    "id, factor_id, factor_name, category_path, product_category, origin, "
    "feeding_mode, product_name, date, metric_value, unit, price_type, "
    "compare_date, change_value, change_ratio, source, raw_json, updated_at"
)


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
    """分页查询宏观数据"""
    global _macro_table_ensured
    if not _macro_table_ensured:
        ensure_macro_table()
        _macro_table_ensured = True
    conn = _get_conn()
    try:
        conditions, params = [], []

        if keyword:
            kp = f"%{keyword}%"
            conditions.append("(factor_name LIKE ? OR category_path LIKE ? OR product_category LIKE ? OR unit LIKE ?)")
            params.extend([kp, kp, kp, kp])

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
            conditions.append("updated_at >= ?")
            params.append(start_date)
        if end_date:
            conditions.append("updated_at <= ?")
            end_date_val = end_date
            if len(end_date_val) == 10:  # YYYY-MM-DD
                end_date_val += " 23:59:59"
            params.append(end_date_val)

        w = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        validate_where_clause(w)
        
        # 优化：如果没有任何筛选条件，直接从 sqlite_stat1 或通过 MAX(rowid) 估算总数，避免全表扫描 COUNT(*)
        if not conditions:
            # 尝试快速获取总数
            try:
                total = conn.execute("SELECT MAX(rowid) FROM mooket_macro_data").fetchone()[0] or 0
            except Exception:
                total = conn.execute(f"SELECT COUNT(*) FROM mooket_macro_data {w}", params).fetchone()[0]
        else:
            total = conn.execute(f"SELECT COUNT(*) FROM mooket_macro_data {w}", params).fetchone()[0]

        order = "ORDER BY updated_at DESC, id DESC"
        if sort_by and sort_by in VALID_MACRO_SORT_COLS:
            order = f"ORDER BY {sort_by} {'ASC' if sort_order.lower() == 'asc' else 'DESC'}"

        offset = (page - 1) * page_size
        rows = conn.execute(
            f"SELECT {_MACRO_QUERY_COLUMNS} FROM mooket_macro_data {w} {order} LIMIT ? OFFSET ?",
            params + [page_size, offset],
        ).fetchall()

        data = []
        for row in rows:
            item = _dict(row)
            data.append(
                {
                    **item,
                    "sku_code": item.get("factor_id") or "",
                    "factory_code": "",
                    "spot_price": item.get("metric_value"),
                    "supply_type": "宏观数据",
                    "product_name": item.get("factor_name") or item.get("product_name") or "",
                    "macro_source": item.get("source") or "macro_api",
                }
            )

        return {
            "data": data,
            "total": total,
            "page": page,
            "pageSize": page_size,
            "totalPages": (total + page_size - 1) // page_size,
        }
    finally:
        conn.close()
