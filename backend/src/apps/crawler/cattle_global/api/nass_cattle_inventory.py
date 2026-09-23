"""NASS Cattle Inventory API —— FastAPI 路由。

提供 USDA NASS Cattle Inventory 牛只存栏数据查询接口。
端点由父 router include_router 时添加 prefix。
"""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

from fastapi import APIRouter, Query

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["牛只存栏"])


def _get_connection() -> sqlite3.Connection:
    """获取 SQLite 连接（短生命周期）。"""
    db_path = settings.DB_PATHS.get("usa", "")
    conn = sqlite3.connect(str(db_path), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@router.get("/")
async def get_nass_cattle_inventory(
    start_year: int | None = Query(None, description="起始年份"),
    end_year: int | None = Query(None, description="结束年份"),
    statisticcat_desc: str | None = Query(None, description="统计类别: INVENTORY, PRODUCTION"),
) -> ApiResponse[dict[str, Any]]:
    """查询 USDA NASS Cattle Inventory 牛只存栏与犊牛产量数据。

    返回牛只存栏 (Inventory)、犊牛产量 (Calf Crop)、母牛存栏 (Cow Inventory)、
    育肥牛存栏 (Cattle on Feed) 等年度数据。

    数据来源：nass_cattle_inventory 表（cattle_usa.db）。
    """
    conn = _get_connection()
    try:
        cur = conn.cursor()

        # 检查表是否存在
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='nass_cattle_inventory'")
        if cur.fetchone() is None:
            return ApiResponse(
                success=True,
                data={
                    "data": [],
                    "series": {},
                    "total": 0,
                },
            )

        where_clauses: list[str] = []
        params: list[Any] = []

        if start_year is not None:
            where_clauses.append("year >= ?")
            params.append(start_year)
        if end_year is not None:
            where_clauses.append("year <= ?")
            params.append(end_year)
        if statisticcat_desc:
            where_clauses.append("statisticcat_desc = ?")
            params.append(statisticcat_desc)

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        cur.execute(
            f"""
            SELECT id, year, period_type, period_desc,
                   commodity_desc, short_desc, statisticcat_desc,
                   unit_desc, value,
                   state_name, state_alpha, reference_period_desc,
                   inserted_at
            FROM nass_cattle_inventory
            WHERE {where_sql}
            ORDER BY year, short_desc
            """,
            params,
        )
        rows = cur.fetchall()

        data: list[dict[str, Any]] = []
        for row in rows:
            data.append(
                {
                    "id": row["id"],
                    "year": int(row["year"]),
                    "period_type": row["period_type"] or "ANNUAL",
                    "period_desc": row["period_desc"] or "YEAR",
                    "commodity_desc": row["commodity_desc"] or "CATTLE",
                    "short_desc": row["short_desc"] or "",
                    "statisticcat_desc": row["statisticcat_desc"] or "",
                    "unit_desc": row["unit_desc"] or "",
                    "value": float(row["value"] or 0),
                    "state_name": row["state_name"] or "US TOTAL",
                    "state_alpha": row["state_alpha"] or "US",
                    "reference_period_desc": row["reference_period_desc"] or "",
                    "inserted_at": row["inserted_at"] or "",
                }
            )

        # 按 short_desc 分组
        series_map: dict[str, list[dict[str, Any]]] = {}
        for item in data:
            desc = item["short_desc"]
            if desc not in series_map:
                series_map[desc] = []
            series_map[desc].append(
                {
                    "year": item["year"],
                    "value": item["value"],
                    "unit": item["unit_desc"],
                }
            )

        return ApiResponse(
            success=True,
            data={
                "data": data,
                "series": series_map,
                "total": len(data),
            },
        )

    except sqlite3.OperationalError as exc:
        logger.warning("Failed to query nass_cattle_inventory: %s", exc)
        return ApiResponse(
            success=True,
            data={
                "data": [],
                "series": {},
                "total": 0,
            },
        )
    finally:
        conn.close()
