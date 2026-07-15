"""NASS Cold Storage 冻肉库存 API —— FastAPI 路由。

提供 USDA NASS Cold Storage 冻肉库存月度数据查询接口。
端点由父 router include_router 时添加 prefix。
"""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

from fastapi import APIRouter, Query

from backend.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["冻肉库存"])


def _get_connection() -> sqlite3.Connection:
    """获取 SQLite 连接（短生命周期）。"""
    db_path = settings.DB_PATHS.get("usa", "")
    conn = sqlite3.connect(str(db_path), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@router.get("/")
async def get_cold_storage(
    start: str | None = Query(None, description="起始年份（YYYY）"),
    end: str | None = Query(None, description="结束年份（YYYY）"),
    commodity: str | None = Query(None, description="商品类型过滤，如 'BEEF'、'PORK'"),
) -> dict[str, Any]:
    """查询 USDA NASS Cold Storage 冻肉库存月度数据。

    返回按商品类型分组的月度库存量序列。

    数据来源：nass_cold_storage 表（cattle_usa.db）。
    """
    conn = _get_connection()
    try:
        cur = conn.cursor()

        # 检查表是否存在
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='nass_cold_storage'")
        if cur.fetchone() is None:
            return {
                "success": True,
                "data": [],
                "series": {},
                "commodities": [],
                "total": 0,
            }

        where_clauses: list[str] = []
        params: list[Any] = []

        if start:
            where_clauses.append("year >= ?")
            params.append(int(start))
        if end:
            where_clauses.append("year <= ?")
            params.append(int(end))
        if commodity:
            where_clauses.append("commodity_desc = ?")
            params.append(commodity)

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        cur.execute(
            f"""
            SELECT
                year,
                period_type,
                period_desc,
                commodity_desc,
                short_desc,
                statisticcat_desc,
                unit_desc,
                value,
                state_name,
                state_alpha,
                reference_period_desc
            FROM nass_cold_storage
            WHERE {where_sql}
            ORDER BY year, period_desc, commodity_desc
            """,
            params,
        )
        rows = cur.fetchall()

        data: list[dict[str, Any]] = []
        for row in rows:
            data.append(
                {
                    "year": int(row["year"]),
                    "period_type": row["period_type"] or "MONTHLY",
                    "period_desc": row["period_desc"] or "",
                    "commodity_desc": row["commodity_desc"] or "",
                    "short_desc": row["short_desc"] or "",
                    "statisticcat_desc": row["statisticcat_desc"] or "STORAGE",
                    "unit_desc": row["unit_desc"] or "",
                    "value": float(row["value"] or 0),
                    "state_name": row["state_name"] or "US TOTAL",
                    "state_alpha": row["state_alpha"] or "US",
                    "reference_period_desc": row["reference_period_desc"] or "",
                }
            )

        # 按 commodity_desc 分组
        series_map: dict[str, list[dict[str, Any]]] = {}
        commodities: set[str] = set()
        for item in data:
            comm = item["commodity_desc"]
            commodities.add(comm)
            if comm not in series_map:
                series_map[comm] = []
            # 构建日期字符串 YYYY-MM (period_desc 如 "JAN", "FEB")
            month_map: dict[str, str] = {
                "JAN": "01",
                "FEB": "02",
                "MAR": "03",
                "APR": "04",
                "MAY": "05",
                "JUN": "06",
                "JUL": "07",
                "AUG": "08",
                "SEP": "09",
                "OCT": "10",
                "NOV": "11",
                "DEC": "12",
            }
            pd = item["period_desc"].upper()[:3]
            month = month_map.get(pd, "01")
            date_str = f"{item['year']}-{month}"
            series_map[comm].append(
                {
                    "date": date_str,
                    "value": item["value"],
                    "unit": item["unit_desc"],
                }
            )

        return {
            "success": True,
            "data": data,
            "series": {comm: series_map[comm] for comm in sorted(commodities)},
            "commodities": sorted(commodities),
            "total": len(data),
        }

    except sqlite3.OperationalError as exc:
        logger.warning("Failed to query nass_cold_storage: %s", exc)
        return {"success": True, "data": [], "series": {}, "commodities": [], "total": 0}
    finally:
        conn.close()
