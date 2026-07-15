"""USDA ERS Feed Grains API —— FastAPI 路由。

提供 USDA ERS Feed Grains Yearbook 饲料谷物数据查询接口。
端点由父 router include_router 时添加 prefix。
"""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

from fastapi import APIRouter, Query

from backend.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["饲料谷物"])


def _get_connection() -> sqlite3.Connection:
    """获取 SQLite 连接（短生命周期）。"""
    db_path = settings.DB_PATHS.get("usa", "")
    conn = sqlite3.connect(str(db_path), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@router.get("/")
async def get_ers_feed_grains(
    commodity: str | None = Query(None, description="商品过滤，如 'Corn'、'Soybeans'、'Wheat'"),
    metric: str | None = Query(None, description="指标过滤，如 'Production'、'Feed and residual use'"),
    start_year: int | None = Query(None, description="起始年份"),
    end_year: int | None = Query(None, description="结束年份"),
) -> dict[str, Any]:
    """查询 USDA ERS Feed Grains Yearbook 饲料谷物数据。

    返回玉米、大豆、小麦等饲料谷物的 Feed Use, Production, Stocks 数据。

    数据来源：ers_feed_grains 表（cattle_usa.db）。
    """
    conn = _get_connection()
    try:
        cur = conn.cursor()

        # 检查表是否存在
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='ers_feed_grains'")
        if cur.fetchone() is None:
            return {
                "success": True,
                "data": [],
                "series": {},
                "commodities": [],
                "metrics": [],
                "total": 0,
            }

        where_clauses: list[str] = []
        params: list[Any] = []

        if commodity:
            where_clauses.append("commodity = ?")
            params.append(commodity)
        if metric:
            where_clauses.append("metric LIKE ?")
            params.append(f"%{metric}%")
        if start_year is not None:
            where_clauses.append("year >= ?")
            params.append(start_year)
        if end_year is not None:
            where_clauses.append("year <= ?")
            params.append(end_year)

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        cur.execute(
            f"""
            SELECT id, commodity, metric, unit, year, value, source_url, fetched_at
            FROM ers_feed_grains
            WHERE {where_sql}
            ORDER BY commodity, metric, year
            """,
            params,
        )
        rows = cur.fetchall()

        data: list[dict[str, Any]] = []
        for row in rows:
            data.append(
                {
                    "id": row["id"],
                    "commodity": row["commodity"] or "",
                    "metric": row["metric"] or "",
                    "unit": row["unit"] or "",
                    "year": int(row["year"]),
                    "value": float(row["value"] or 0),
                    "source_url": row["source_url"] or "",
                    "fetched_at": row["fetched_at"] or "",
                }
            )

        # 按 commodity + metric 分组
        series_map: dict[str, list[dict[str, Any]]] = {}
        commodities: set[str] = set()
        metrics: set[str] = set()
        for item in data:
            comm = item["commodity"]
            met = item["metric"]
            commodities.add(comm)
            metrics.add(met)
            key = f"{comm} - {met}"
            if key not in series_map:
                series_map[key] = []
            series_map[key].append(
                {
                    "year": item["year"],
                    "value": item["value"],
                    "unit": item["unit"],
                }
            )

        return {
            "success": True,
            "data": data,
            "series": series_map,
            "commodities": sorted(commodities),
            "metrics": sorted(metrics),
            "total": len(data),
        }

    except sqlite3.OperationalError as exc:
        logger.warning("Failed to query ers_feed_grains: %s", exc)
        return {
            "success": True,
            "data": [],
            "series": {},
            "commodities": [],
            "metrics": [],
            "total": 0,
        }
    finally:
        conn.close()
