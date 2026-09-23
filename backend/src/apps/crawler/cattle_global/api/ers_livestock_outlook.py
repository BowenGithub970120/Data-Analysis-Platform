"""USDA ERS Livestock Outlook API —— FastAPI 路由。

提供 USDA ERS Livestock, Dairy, and Poultry Outlook 牛肉预测数据查询接口。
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

router = APIRouter(tags=["牛肉展望"])


def _get_connection() -> sqlite3.Connection:
    """获取 SQLite 连接（短生命周期）。"""
    db_path = settings.DB_PATHS.get("usa", "")
    conn = sqlite3.connect(str(db_path), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@router.get("/")
async def get_ers_livestock_outlook(
    category: str | None = Query(None, description="分类过滤: production, consumption, exports, imports, prices"),
    year: int | None = Query(None, description="年份过滤"),
    is_forecast: int | None = Query(None, description="是否预测: 1=预测, 0=实际"),
) -> ApiResponse[dict[str, Any]]:
    """查询 USDA ERS Livestock, Dairy, and Poultry Outlook 牛肉预测数据。

    返回牛肉产量、消费、出口、进口的预测与实际数据。

    数据来源：ers_livestock_outlook 表（cattle_usa.db）。
    """
    conn = _get_connection()
    try:
        cur = conn.cursor()

        # 检查表是否存在
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='ers_livestock_outlook'")
        if cur.fetchone() is None:
            return ApiResponse(
                success=True,
                data={
                    "data": [],
                    "series": {},
                    "categories": [],
                    "total": 0,
                },
            )

        where_clauses: list[str] = []
        params: list[Any] = []

        if category:
            where_clauses.append("category = ?")
            params.append(category)
        if year is not None:
            where_clauses.append("year = ?")
            params.append(year)
        if is_forecast is not None:
            where_clauses.append("is_forecast = ?")
            params.append(is_forecast)

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        cur.execute(
            f"""
            SELECT id, category, metric, unit, year, quarter,
                   value, is_forecast, source_url, fetched_at
            FROM ers_livestock_outlook
            WHERE {where_sql}
            ORDER BY category, year, quarter
            """,
            params,
        )
        rows = cur.fetchall()

        data: list[dict[str, Any]] = []
        for row in rows:
            data.append(
                {
                    "id": row["id"],
                    "category": row["category"] or "",
                    "metric": row["metric"] or "",
                    "unit": row["unit"] or "",
                    "year": int(row["year"]),
                    "quarter": row["quarter"] or "",
                    "value": float(row["value"] or 0),
                    "is_forecast": bool(row["is_forecast"]),
                    "source_url": row["source_url"] or "",
                    "fetched_at": row["fetched_at"] or "",
                }
            )

        # 按 category 分组
        series_map: dict[str, list[dict[str, Any]]] = {}
        categories: set[str] = set()
        for item in data:
            cat = item["category"]
            categories.add(cat)
            if cat not in series_map:
                series_map[cat] = []
            series_map[cat].append(
                {
                    "year": item["year"],
                    "quarter": item["quarter"],
                    "metric": item["metric"],
                    "value": item["value"],
                    "unit": item["unit"],
                    "is_forecast": item["is_forecast"],
                }
            )

        return ApiResponse(
            success=True,
            data={
                "data": data,
                "series": series_map,
                "categories": sorted(categories),
                "total": len(data),
            },
        )

    except sqlite3.OperationalError as exc:
        logger.warning("Failed to query ers_livestock_outlook: %s", exc)
        return ApiResponse(
            success=True,
            data={
                "data": [],
                "series": {},
                "categories": [],
                "total": 0,
            },
        )
    finally:
        conn.close()
