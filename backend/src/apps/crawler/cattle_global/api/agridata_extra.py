"""D2 Agridata 奶制品额外端点

为前端 D2 Dairy Section 提供 agridata_dairy_prices 和 agridata_raw_milk_prices
两张表的数据查询端点。

数据源：cattle_europe.db（通过 settings.DB_PATHS["agridata"] 查找）

端点（父 router 前缀 /api/cattle-global）：
  GET /agridata/dairy-prices   → 奶制品价格
  GET /agridata/raw-milk-prices → 原料奶价格

返回格式参考 climate_extra.py：{"data": [...], "total": N}
"""

from __future__ import annotations

import logging
import os
import sqlite3
from typing import Any

from fastapi import APIRouter, Query

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.shared.common.sql_helpers import safe_table_name
from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/agridata", tags=["Cattle Global Agridata 奶制品"])


def _resolve_agridata_db() -> str:
    """解析 Agridata 数据库路径（cattle_europe.db）。"""
    from pathlib import Path

    configured = str(settings.DB_PATHS.get("agridata", ""))
    if configured and Path(configured).exists():
        return configured

    # 回退：os.walk 查找
    for root, _, files in os.walk(os.getcwd()):
        if "cattle_europe.db" in files and "cattle_global" in root:
            return os.path.join(root, "cattle_europe.db")

    return configured


def _ensure_tables(db_path: str) -> None:
    """确保 agridata_dairy_prices 和 agridata_raw_milk_prices 表存在。"""
    ddl_dairy = """
        CREATE TABLE IF NOT EXISTS agridata_dairy_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_state_code TEXT NOT NULL,
            member_state_name TEXT,
            product_name TEXT NOT NULL,
            begin_date TEXT NOT NULL,
            end_date TEXT,
            price REAL NOT NULL,
            price_currency TEXT DEFAULT 'EUR',
            price_unit TEXT DEFAULT '€/100Kg',
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(member_state_code, begin_date, product_name)
        )
    """
    ddl_raw_milk = """
        CREATE TABLE IF NOT EXISTS agridata_raw_milk_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_state_code TEXT NOT NULL,
            member_state_name TEXT,
            product_name TEXT NOT NULL,
            begin_date TEXT NOT NULL,
            end_date TEXT,
            price REAL NOT NULL,
            price_currency TEXT DEFAULT 'EUR',
            price_unit TEXT DEFAULT '€/100Kg',
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(member_state_code, begin_date, product_name)
        )
    """
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(ddl_dairy)
        conn.execute(ddl_raw_milk)
        conn.commit()
    finally:
        conn.close()


def _query_agridata_table(
    table_name: str,
    member_state_code: str | None = None,
    product_name: str | None = None,
    start: str | None = None,
    end: str | None = None,
    limit: int = 10000,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """查询 Agridata 表并返回 (rows, total)。"""
    safe_table_name(table_name)  # 表名防御校验（当前调用点均为字面量，防未来误用拼入动态值）
    db_path = _resolve_agridata_db()
    if not os.path.exists(db_path):
        logger.warning("Agridata DB not found at %s", db_path)
        return [], 0

    _ensure_tables(db_path)

    where = ["1=1"]
    params: list[Any] = []

    if member_state_code:
        where.append("member_state_code = ?")
        params.append(member_state_code)
    if product_name:
        where.append("product_name = ?")
        params.append(product_name)
    if start:
        where.append("begin_date >= ?")
        params.append(start)
    if end:
        where.append("begin_date <= ?")
        params.append(end)

    where_clause = " AND ".join(where)

    # 总数查询
    count_sql = f'SELECT COUNT(*) FROM "{table_name}" WHERE {where_clause}'
    # 数据查询
    data_sql = f"""
        SELECT id, member_state_code, member_state_name, product_name,
               begin_date, end_date, price, price_currency, price_unit, created_at
        FROM "{table_name}"
        WHERE {where_clause}
        ORDER BY begin_date ASC
        LIMIT ? OFFSET ?
    """

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        total_cur = conn.execute(count_sql, params)
        row = total_cur.fetchone()
        total = int(row[0]) if row and row[0] is not None else 0

        data_params = list(params) + [limit, offset]
        data_cur = conn.execute(data_sql, data_params)
        rows = [dict(row) for row in data_cur.fetchall()]
    finally:
        conn.close()

    return rows, total


# ═══════════════════════════════════════════════════════════════════════════
# GET /agridata/dairy-prices
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/dairy-prices")
async def get_dairy_prices(
    member_state_code: str | None = Query(None, description="成员国代码，如 DE, FR, EU"),
    product_name: str | None = Query(None, description="产品名称过滤"),
    start: str | None = Query(None, description="起始日期 YYYY-MM-DD"),
    end: str | None = Query(None, description="结束日期 YYYY-MM-DD"),
    limit: int = Query(10000, ge=1, le=50000, description="返回条数上限"),
    offset: int = Query(0, ge=0, description="偏移量"),
) -> ApiResponse[dict[str, Any]]:
    """获取 Agridata 奶制品价格数据。

    查询 agridata_dairy_prices 表。

    Returns:
        { success: true, data: { data: [...], total: N } }
    """
    rows, total = _query_agridata_table(
        "agridata_dairy_prices",
        member_state_code=member_state_code,
        product_name=product_name,
        start=start,
        end=end,
        limit=limit,
        offset=offset,
    )
    return ApiResponse(success=True, data={"data": rows, "total": total})


# ═══════════════════════════════════════════════════════════════════════════
# GET /agridata/raw-milk-prices
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/raw-milk-prices")
async def get_raw_milk_prices(
    member_state_code: str | None = Query(None, description="成员国代码，如 DE, FR, EU"),
    product_name: str | None = Query(None, description="产品名称过滤"),
    start: str | None = Query(None, description="起始日期 YYYY-MM-DD"),
    end: str | None = Query(None, description="结束日期 YYYY-MM-DD"),
    limit: int = Query(10000, ge=1, le=50000, description="返回条数上限"),
    offset: int = Query(0, ge=0, description="偏移量"),
) -> ApiResponse[dict[str, Any]]:
    """获取 Agridata 原料奶价格数据。

    查询 agridata_raw_milk_prices 表。

    Returns:
        { success: true, data: { data: [...], total: N } }
    """
    rows, total = _query_agridata_table(
        "agridata_raw_milk_prices",
        member_state_code=member_state_code,
        product_name=product_name,
        start=start,
        end=end,
        limit=limit,
        offset=offset,
    )
    return ApiResponse(success=True, data={"data": rows, "total": total})
