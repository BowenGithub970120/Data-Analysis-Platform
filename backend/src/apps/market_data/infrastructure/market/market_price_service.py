"""综合价格数据 Service — 合并牧集数据与必孚数据。

负责：
- 产品/价格/宏观数据的 CRUD 操作
- DISTINCT 查询
- 分页查询与条件构建
"""

from __future__ import annotations

import logging
import os
import re
import time

from backend.src.shared.common.db_path import get_db_path
from backend.src.shared.common.sql_helpers import validate_where_clause
from backend.src.shared.core.helpers import build_multi_value_condition, get_sqlite_connection, row_to_dict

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
        row = conn.execute("SELECT COUNT(*) FROM products " + w, params).fetchone()
        total = int(row[0]) if row and row[0] is not None else 0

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
    cursor_date: str | None = None,
    cursor_id: int | None = None,
) -> dict:
    """分页查询价格列表（关联 products 表）

    支持游标分页：当 cursor_date 和 cursor_id 同时提供时，使用
    WHERE (date < cursor_date OR (date = cursor_date AND id < cursor_id))
    替代 OFFSET，避免大偏移量扫描（12x 加速，见 benchmark）。
    游标模式仅支持默认排序 date DESC, id DESC。
    """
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

        # 游标条件：替代 OFFSET，消除大偏移量扫描
        use_cursor = cursor_date is not None and cursor_id is not None
        if use_cursor:
            conditions.append("(p.date < ? OR (p.date = ? AND p.id < ?))")
            params.extend([cursor_date, cursor_date, cursor_id])

        w = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        validate_where_clause(w)

        join_sql = "FROM prices p LEFT JOIN products pr ON p.sku_code = pr.sku_code"
        row = conn.execute("SELECT COUNT(*) " + join_sql + " " + w, params).fetchone()
        total = int(row[0]) if row and row[0] is not None else 0

        # 游标模式固定使用 date DESC, id DESC 排序（与游标方向一致）
        if use_cursor:
            order = "ORDER BY p.date DESC, p.id DESC"
        else:
            order = "ORDER BY p.date DESC, p.id DESC"
            if sort_by and sort_by in VALID_PRICE_SORT_COLS:
                prefix = (
                    "pr."
                    if sort_by in ("product_category", "origin", "feeding_mode", "product_name", "data_source")
                    else "p."
                )
                order = f"ORDER BY {prefix}{sort_by} {'ASC' if sort_order.lower() == 'asc' else 'DESC'}"

        select_cols = """
            p.id, p.sku_code, p.factory_code, p.date, p.supply_type, p.price_type, p.price,
            p.currency_type, p.grade,
            p.spec, p.warehouse, p.quantity,
            pr.data_source, pr.product_category, pr.origin, pr.feeding_mode, pr.product_name
        """

        if use_cursor:
            # 游标分页：不需要 OFFSET
            rows = conn.execute(
                "SELECT " + select_cols + " " + join_sql + " " + w + " " + order + " LIMIT ?",
                params + [page_size],
            ).fetchall()
        else:
            # 传统 OFFSET 分页（向后兼容）
            offset = (page - 1) * page_size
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

        row = conn.execute("SELECT COUNT(*) FROM mooket_macro_data " + w, params).fetchone()
        total = int(row[0]) if row and row[0] is not None else 0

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

# 固定维度（data_source/feeding_mode/supply_type/price_type/currency_type/grade + macro*）
# 与级联参数完全无关，属于全局静态维度：分析工具单次进程内数据基本不变。
# 用带 TTL 的模块级缓存，避免每次 get_distinct_all 都重算约 11 条 DISTINCT 查询。
# TTL 防止爬虫热更新数据库后缓存长期过期。级联维度（随上游参数变化）不进此缓存。
_FIXED_DISTINCT_CACHE: dict = {"data": None, "ts": 0}
# TTL 可通过环境变量 MARKET_FIXED_DISTINCT_TTL 配置（秒），默认 300；爬虫重导后最多滞后该时长。
_FIXED_DISTINCT_TTL = int(os.environ.get("MARKET_FIXED_DISTINCT_TTL", "300"))
# factory_code 占位值（无 sku 映射时的哨兵），仅在级联激活时排除，避免影响历史全局调用。
_FACTORY_CODE_SENTINEL = "-"


def invalidate_fixed_distinct_cache() -> None:
    """手动失效固定维度缓存（如爬虫重导后立即使下拉刷新，无需等待 TTL 过期）。"""
    _FIXED_DISTINCT_CACHE["data"] = None
    _FIXED_DISTINCT_CACHE["ts"] = 0


def _get_fixed_distinct(conn) -> dict:
    """计算（命中缓存则复用）与级联参数无关的固定全局维度去重结果。

    返回前做防御性拷贝（逐 list 复制），避免调用方原地改动 list 污染模块级缓存。
    """
    now = time.time()
    cache = _FIXED_DISTINCT_CACHE
    if cache["data"] is not None and (now - cache["ts"]) < _FIXED_DISTINCT_TTL:
        fixed = cache["data"]
    else:
        fixed = {}
        for col in ["data_source", "feeding_mode"]:
            rows = conn.execute(
                "SELECT DISTINCT " + col + " FROM products WHERE " + col + " IS NOT NULL AND " + col + " != ''"
            ).fetchall()
            fixed[col] = [r[0] for r in rows]

        for col in ["supply_type", "price_type", "currency_type", "grade"]:
            rows = conn.execute(
                "SELECT DISTINCT " + col + " FROM prices WHERE " + col + " IS NOT NULL AND " + col + " != ''"
            ).fetchall()
            fixed[col] = [r[0] for r in rows]

        for col in ["factor_name", "category_path", "product_category", "unit", "price_type"]:
            rows = conn.execute(
                "SELECT DISTINCT " + col + " FROM mooket_macro_data WHERE " + col + " IS NOT NULL AND " + col + " != ''"
            ).fetchall()
            fixed[f"macro{col.replace('_', ' ').title().replace(' ', '')}"] = [r[0] for r in rows]

        cache["data"] = fixed
        cache["ts"] = now
    # 防御性拷贝：调用方与缓存共享 dict 但各自持有独立 list，避免原地修改污染全局缓存
    return {k: list(v) for k, v in fixed.items()}


def get_distinct_all(
    product_category: str | None = None,
    origin: str | None = None,
    factory_code: str | None = None,
    product_name: str | None = None,
    data_source: str | None = None,
) -> dict:
    """获取所有筛选项（产品、价格、宏观数据）。

    四级级联筛选（category → origin → factory_code → product_name）：
    传入筛选条件时，各级 distinct 采用“分面（faceted）收窄”——按除自身外的其他
    已选条件（含下游维度）过滤，实现联动选项收窄；不传参数（无参历史调用）时
    恢复独立表全局去重，行为与历史一致。
    """
    conn = _get_conn()
    try:
        res = {}

        # 非级联维度：固定全局维度（与级联参数无关），命中缓存直接复用，避免每次重算
        res.update(_get_fixed_distinct(conn))

        # 级联维度分流：
        #  - 无参历史调用（use_join=False）：从独立表全局去重，行为与改造前一致；
        #  - 级联激活（use_join=True，前端始终传 dataSource 使 cascade_active 恒 True）：
        #    走 prices JOIN products，采用分面（faceted）收窄——按除自身外的其他已选
        #    条件（含下游维度）过滤，实现联动选项收窄。
        join_sql = "FROM prices p JOIN products pr ON p.sku_code = pr.sku_code"
        cascade_active = any(v for v in (product_category, origin, factory_code, product_name, data_source) if v)
        use_join = cascade_active

        def filters_except(*exclude: str):
            conditions: list[str] = []
            params: list = []
            for col, val in [
                ("pr.data_source", data_source),
                ("pr.product_category", product_category),
                ("pr.origin", origin),
                ("pr.product_name", product_name),
                ("p.factory_code", factory_code),
            ]:
                if col in exclude or not val:
                    continue
                cond, p = build_multi_value_condition(col, val)
                if cond:
                    conditions.append(cond)
                    params.extend(p)
            return conditions, params

        def distinct(
            join_col: str,
            indep_table: str,
            indep_col: str,
            res_key: str,
            join: bool,
        ) -> list:
            # factory_code 占位值（哨兵）只在级联激活时过滤，避免影响历史全局调用
            exclude_sentinel = _FACTORY_CODE_SENTINEL if (res_key == "factory_code" and cascade_active) else None
            if join:
                conditions, params = filters_except(join_col)
                base_params = [""]
                where = f"WHERE {join_col} IS NOT NULL AND {join_col} != ?"
                for c in conditions:
                    where += f" AND {c}"
                # 纵深防御：校验拼接后的 WHERE 片段标识符（列名均在白名单内，不会报错）
                validate_where_clause(where)
                sql = f"SELECT DISTINCT {join_col} {join_sql} {where}"
                if exclude_sentinel:
                    sql += f" AND {join_col} != ?"
                    params.append(exclude_sentinel)
                return [r[0] for r in conn.execute(sql, base_params + params).fetchall()]
            # 无参历史分支：独立表全量去重，无动态条件，无需校验
            sql = f"SELECT DISTINCT {indep_col} FROM {indep_table} WHERE {indep_col} IS NOT NULL AND {indep_col} != ?"
            if exclude_sentinel:
                sql += f" AND {indep_col} != ?"
                return [r[0] for r in conn.execute(sql, ["", exclude_sentinel]).fetchall()]
            return [r[0] for r in conn.execute(sql, [""]).fetchall()]

        # 级联维度：以循环处理，新增维度（如第 5 级）仅需扩展此表
        # (JOIN 列, 独立表, 独立表列, 结果 key)
        cascade_cols = [
            ("pr.product_category", "products", "product_category", "product_category"),
            ("pr.origin", "products", "origin", "origin"),
            ("pr.product_name", "products", "product_name", "product_name"),
            ("p.factory_code", "prices", "factory_code", "factory_code"),
        ]
        for join_col, indep_table, indep_col, res_key in cascade_cols:
            res[res_key] = distinct(join_col, indep_table, indep_col, res_key, join=use_join)
        return res
    finally:
        conn.close()
