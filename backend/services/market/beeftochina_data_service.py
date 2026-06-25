"""必孚数据 Service — 从 beeftochina_data_router.py 提取的业务逻辑层。

负责：
- 价格数据的 CRUD 操作
- DISTINCT 查询
- 统计查询

Router 层只保留：参数校验 → 调用 service → 返回结果
"""

from __future__ import annotations

import logging
import os

from backend.core.helpers import build_multi_value_condition, get_sqlite_connection, row_to_dict
from backend.utils.db_path import get_db_path
from backend.utils.sql_helpers import validate_where_clause

logger = logging.getLogger(__name__)

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB_PATH = get_db_path("beeftochina_prices.db")

_VALID_SORT_COLS = {"供货类型", "产地", "部位", "价格", "货币类型", "等级", "更新时间", "厂号", "饲养方式"}
_VALID_DISTINCT_COLS = {"供货类型", "产地", "部位", "等级", "厂号", "饲养方式", "货币类型", "更新时间"}


def _get_db():
    return get_sqlite_connection(DB_PATH, "必孚数据")


def _dict(row):
    return row_to_dict(row)


# ── 产品查询 ──────────────────────────────────────────────────────────────


def query_products(
    page: int = 1,
    page_size: int = 20,
    keyword: str | None = None,
    supply_type: str | None = None,
    location: str | None = None,
    part: str | None = None,
    grade: str | None = None,
    factory_number: str | None = None,
    feeding_method: str | None = None,
    currency_type: str | None = None,
    updated_at: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    price_min: float | None = None,
    price_max: float | None = None,
    sort_by: str | None = None,
    sort_order: str = "desc",
) -> dict:
    """分页查询必孚价格列表"""
    conn = _get_db()
    try:
        conditions, params = [], []
        if keyword:
            conditions.append("(产地 LIKE ? OR 部位 LIKE ? OR 厂号 LIKE ?)")
            kp = f"%{keyword}%"
            params.extend([kp, kp, kp])
        for col, val in [
            ("供货类型", supply_type),
            ("产地", location),
            ("部位", part),
            ("等级", grade),
            ("厂号", factory_number),
            ("饲养方式", feeding_method),
            ("货币类型", currency_type),
            ("更新时间", updated_at),
        ]:
            cond, p = build_multi_value_condition(col, val)
            if cond:
                conditions.append(cond)
                params.extend(p)
        if date_from:
            conditions.append("更新时间 >= ?")
            params.append(date_from)
        if date_to:
            conditions.append("更新时间 <= ?")
            date_to_val = date_to
            if len(date_to_val) == 10:
                date_to_val += " 23:59:59"
            params.append(date_to_val)
        if price_min is not None:
            conditions.append("价格 >= ?")
            params.append(price_min)
        if price_max is not None:
            conditions.append("价格 <= ?")
            params.append(price_max)
        w = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        validate_where_clause(w)
        total = conn.execute(f"SELECT COUNT(*) FROM prices {w}", params).fetchone()[0]
        order = "ORDER BY id DESC"
        if sort_by and sort_by in _VALID_SORT_COLS:
            order = f"ORDER BY {sort_by} {'ASC' if sort_order.lower() == 'asc' else 'DESC'}"
        offset = (page - 1) * page_size
        rows = conn.execute(
            f"SELECT * FROM prices {w} {order} LIMIT ? OFFSET ?", params + [page_size, offset]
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


# ── 创建/更新/删除 ────────────────────────────────────────────────────────


def create_product(data: dict) -> dict:
    """创建必孚价格记录"""
    conn = _get_db()
    try:
        cur = conn.execute(
            """INSERT INTO prices
            (供货类型,产地,部位,价格,货币类型,等级,更新时间,厂号,饲养方式)
            VALUES (?,?,?,?,?,?,?,?,?)""",
            [
                data.get("供货类型"),
                data.get("产地"),
                data.get("部位"),
                data.get("价格"),
                data.get("货币类型"),
                data.get("等级"),
                data.get("更新时间"),
                data.get("厂号"),
                data.get("饲养方式"),
            ],
        )
        conn.commit()
        return {"id": cur.lastrowid, **data}
    finally:
        conn.close()


def get_product(product_id: int) -> dict | None:
    """获取单条价格记录"""
    conn = _get_db()
    try:
        row = conn.execute("SELECT * FROM prices WHERE id=?", [product_id]).fetchone()
        if not row:
            return None
        return _dict(row)
    finally:
        conn.close()


def update_product(product_id: int, data: dict) -> dict:
    """更新必孚价格记录"""
    conn = _get_db()
    try:
        conn.execute(
            """UPDATE prices SET
            供货类型=?,产地=?,部位=?,价格=?,货币类型=?,等级=?,更新时间=?,厂号=?,饲养方式=?
            WHERE id=?""",
            [
                data.get("供货类型"),
                data.get("产地"),
                data.get("部位"),
                data.get("价格"),
                data.get("货币类型"),
                data.get("等级"),
                data.get("更新时间"),
                data.get("厂号"),
                data.get("饲养方式"),
                product_id,
            ],
        )
        conn.commit()
        return {"id": product_id, **data}
    finally:
        conn.close()


def delete_product(product_id: int) -> None:
    """删除单条价格记录"""
    conn = _get_db()
    try:
        conn.execute("DELETE FROM prices WHERE id=?", [product_id])
        conn.commit()
    finally:
        conn.close()


def batch_delete_products(ids: list[int]) -> None:
    """批量删除价格记录"""
    conn = _get_db()
    try:
        placeholders = ",".join(["?"] * len(ids))
        conn.execute(f"DELETE FROM prices WHERE id IN ({placeholders})", ids)
        conn.commit()
    finally:
        conn.close()


# ── DISTINCT 查询 ─────────────────────────────────────────────────────────


def get_distinct_all() -> dict:
    """获取所有字段的去重值"""
    conn = _get_db()
    try:
        results = {}
        fields = ["供货类型", "产地", "部位", "等级", "厂号", "饲养方式", "货币类型", "更新时间"]
        for field in fields:
            if field not in _VALID_DISTINCT_COLS:
                logger.warning(f"[BeefoData] 忽略非法列名: {field}")
                continue
            safe_col = f'"{field}"'
            rows = conn.execute(
                f"SELECT DISTINCT {safe_col} FROM prices "
                f"WHERE {safe_col} IS NOT NULL AND TRIM({safe_col}) != '' "
                f"AND TRIM({safe_col}) != '-' ORDER BY {safe_col}"
            ).fetchall()
            results[field] = [r[0] for r in rows]
        return results
    finally:
        conn.close()


# ── 统计 ──────────────────────────────────────────────────────────────────


def get_statistics() -> dict:
    """获取必孚数据统计"""
    conn = _get_db()
    try:
        total = conn.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
        locations = conn.execute("SELECT COUNT(DISTINCT 产地) FROM prices").fetchone()[0]
        parts = conn.execute("SELECT COUNT(DISTINCT 部位) FROM prices").fetchone()[0]
        grades = conn.execute("SELECT COUNT(DISTINCT 等级) FROM prices").fetchone()[0]
        return {
            "totalCount": total,
            "locationCount": locations,
            "partCount": parts,
            "gradeCount": grades,
        }
    finally:
        conn.close()
