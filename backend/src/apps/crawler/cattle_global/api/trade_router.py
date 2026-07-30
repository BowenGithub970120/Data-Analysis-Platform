"""D4 通用贸易端点

为前端 GlobalTradeSection 提供 6 国贸易数据查询端点。

支持的 table_name：
  - india_exports → DB: cattle_india.db
  - japan_imports → DB: cattle_japan.db
  - korea_imports → DB: cattle_korea.db
  - mexico_exports → DB: cattle_mexico.db
  - paraguay_exports → DB: cattle_paraguay.db
  - south_africa_exports → DB: cattle_south_africa.db

端点（父 router 前缀 /api/v1/cattle-global）：
  GET /trade/data?table={table_name}

返回格式：{"data": [...], "total": N}
"""

from __future__ import annotations

import logging
import os
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from backend.core.config import settings
from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/trade", tags=["Cattle Global 通用贸易"])

# 表名 → 数据库文件映射
DB_PATHS: dict[str, str] = {
    "india_exports": "cattle_india.db",
    "japan_imports": "cattle_japan.db",
    "korea_imports": "cattle_korea.db",
    "mexico_exports": "cattle_mexico.db",
    "paraguay_exports": "cattle_paraguay.db",
    "south_africa_exports": "cattle_south_africa.db",
}

# 每个表对应的实际 SQLite 表名
TABLE_NAMES: dict[str, str] = {
    "india_exports": "india_exports",
    "japan_imports": "japan_imports",
    "korea_imports": "korea_imports",
    "mexico_exports": "mexico_exports",
    "paraguay_exports": "paraguay_exports",
    "south_africa_exports": "south_africa_exports",
}


def _build_alias_mapping(sqlite_table: str) -> str:
    """构建字段别名，将各表不一致的列名统一为前端期望的字段名。

    统一输出: report_date, partner_country, value, quantity_kg, currency, flow, commodity
    """
    # 通用别名规则（按表名适配）
    _ = sqlite3  # ensure sqlite3 imported (used by caller)
    date_col = "date"  # 所有6国表都用 date
    partner_cols = {
        "india_exports": "destination",
        "japan_imports": "origin",
        "korea_imports": "origin",
        "mexico_exports": "destination",
        "paraguay_exports": "destination",
        "south_africa_exports": "destination",
    }
    value_cols = {
        "india_exports": "value_usd",
        "japan_imports": "value_jpy",
        "korea_imports": "value_usd",
        "mexico_exports": "value_usd",
        "paraguay_exports": "value_usd",
        "south_africa_exports": "value_zar",
    }
    partner_col = partner_cols.get(sqlite_table, "destination")
    value_col = value_cols.get(sqlite_table, "value_usd")

    return (
        f"{date_col} AS report_date, "
        f"{partner_col} AS partner_country, "
        f"{value_col} AS value, "
        f"quantity_kg, "
        f"currency, "
        f"flow, "
        f"commodity, "
        f"*"
    )


def _resolve_db_path(table_name: str) -> str:
    """根据 table_name 解析对应的数据库文件路径。"""
    db_file = DB_PATHS.get(table_name)
    if not db_file:
        return ""

    # 先尝试通过 settings.DB_PATHS 查找
    configured = str(settings.DB_PATHS.get(table_name, ""))
    if configured and Path(configured).exists():
        return configured

    # 回退：os.walk 查找
    for root, _, files in os.walk(os.getcwd()):
        if db_file in files and "cattle_global" in root:
            return os.path.join(root, db_file)

    return ""


@router.get("/data")
async def get_trade_data(
    table: str = Query(
        ...,
        description="表名: india_exports | japan_imports | korea_imports | mexico_exports | paraguay_exports | south_africa_exports",
    ),
    start: str | None = Query(None, description="起始日期 YYYY-MM-DD"),
    end: str | None = Query(None, description="结束日期 YYYY-MM-DD"),
    limit: int = Query(10000, ge=1, le=50000, description="返回条数上限"),
    offset: int = Query(0, ge=0, description="偏移量"),
) -> ApiResponse[dict[str, Any]]:
    """获取指定国家的贸易数据。

    Args:
        table: 表名，必须是 DB_PATHS 中定义的键之一
        start: 可选起始日期
        end: 可选结束日期
        limit: 返回条数上限
        offset: 偏移量

    Returns:
        { success: true, data: { data: [...], total: N } }
    """
    if table not in DB_PATHS:
        valid = ", ".join(DB_PATHS.keys())
        raise HTTPException(
            status_code=400,
            detail=f"Invalid table name '{table}'. Valid options: {valid}",
        )

    db_path = _resolve_db_path(table)
    if not db_path or not os.path.exists(db_path):
        logger.warning("Trade DB not found for table=%s (path=%s)", table, db_path)
        return ApiResponse(success=True, data={"data": [], "total": 0})

    sqlite_table = TABLE_NAMES[table]

    # 先确保表存在（参数化查询防 SQL 注入）
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name = ?",
            (sqlite_table,),
        )
        if not cur.fetchone():
            logger.warning("Table '%s' not found in %s", sqlite_table, db_path)
            return ApiResponse(success=True, data={"data": [], "total": 0})
    finally:
        conn.close()

    where = ["1=1"]
    params: list[Any] = []

    if start:
        where.append("date >= ?")
        params.append(start)
    if end:
        where.append("date <= ?")
        params.append(end)

    where_clause = " AND ".join(where)

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        # 总数
        count_sql = f'SELECT COUNT(*) FROM "{sqlite_table}" WHERE {where_clause}'
        total = conn.execute(count_sql, params).fetchone()[0]

        # 数据 — 使用别名映射统一前后端字段名
        # 各表字段名不一致（date/report_date, destination/partner_country, value_usd/value 等）
        # 通过别名统一为：report_date, partner_country, value, quantity_kg, currency, flow, commodity
        alias_mapping = _build_alias_mapping(sqlite_table)
        data_sql = f"""
            SELECT {alias_mapping} FROM "{sqlite_table}"
            WHERE {where_clause}
            ORDER BY date ASC
            LIMIT ? OFFSET ?
        """
        data_params = list(params) + [limit, offset]
        rows = [dict(row) for row in conn.execute(data_sql, data_params).fetchall()]
    finally:
        conn.close()

    return ApiResponse(success=True, data={"data": rows, "total": total})
