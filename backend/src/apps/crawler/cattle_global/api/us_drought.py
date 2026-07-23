"""US Drought Monitor API —— FastAPI 路由。

提供 US Drought Monitor 干旱监测数据查询接口。
端点由父 router include_router 时添加 prefix。
"""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

from fastapi import APIRouter, Query

from backend.core.config import settings
from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["干旱监测"])


def _get_connection() -> sqlite3.Connection:
    """获取 SQLite 连接（短生命周期）。"""
    db_path = settings.DB_PATHS.get("usa", "")
    conn = sqlite3.connect(str(db_path), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@router.get("/")
async def get_us_drought(
    drought_level: str | None = Query(None, description="干旱等级: D0, D1, D2, D3, D4, None"),
    start_date: str | None = Query(None, description="起始日期 (YYYY-MM-DD)"),
    end_date: str | None = Query(None, description="结束日期 (YYYY-MM-DD)"),
) -> ApiResponse[dict[str, Any]]:
    """查询 US Drought Monitor 干旱监测数据。

    返回 D0-D4 各等级干旱面积百分比时间序列。

    数据来源：us_drought_monitor 表（cattle_usa.db）。
    """
    conn = _get_connection()
    try:
        cur = conn.cursor()

        # 检查表是否存在
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='us_drought_monitor'")
        if cur.fetchone() is None:
            return ApiResponse(
                success=True,
                data={
                    "data": [],
                    "series": {},
                    "levels": [],
                    "total": 0,
                },
            )

        where_clauses: list[str] = []
        params: list[Any] = []

        if drought_level:
            where_clauses.append("drought_level = ?")
            params.append(drought_level)
        if start_date:
            where_clauses.append("week_start >= ?")
            params.append(start_date)
        if end_date:
            where_clauses.append("week_start <= ?")
            params.append(end_date)

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        cur.execute(
            f"""
            SELECT id, week_start, week_end, drought_level,
                   area_pct, area_sqmi, total_area_pct,
                   population_affected, source_url, fetched_at
            FROM us_drought_monitor
            WHERE {where_sql}
            ORDER BY week_start, drought_level
            """,
            params,
        )
        rows = cur.fetchall()

        data: list[dict[str, Any]] = []
        for row in rows:
            data.append(
                {
                    "id": row["id"],
                    "week_start": row["week_start"] or "",
                    "week_end": row["week_end"] or "",
                    "drought_level": row["drought_level"] or "",
                    "area_pct": float(row["area_pct"] or 0),
                    "area_sqmi": float(row["area_sqmi"] or 0),
                    "total_area_pct": float(row["total_area_pct"] or 0),
                    "population_affected": int(row["population_affected"] or 0),
                    "source_url": row["source_url"] or "",
                    "fetched_at": row["fetched_at"] or "",
                }
            )

        # 按 drought_level 分组
        series_map: dict[str, list[dict[str, Any]]] = {}
        levels: set[str] = set()
        for item in data:
            level = item["drought_level"]
            levels.add(level)
            if level not in series_map:
                series_map[level] = []
            series_map[level].append(
                {
                    "date": item["week_start"],
                    "area_pct": item["area_pct"],
                }
            )

        return ApiResponse(
            success=True,
            data={
                "data": data,
                "series": series_map,
                "levels": sorted(levels),
                "total": len(data),
            },
        )

    except sqlite3.OperationalError as exc:
        logger.warning("Failed to query us_drought_monitor: %s", exc)
        return ApiResponse(
            success=True,
            data={
                "data": [],
                "series": {},
                "levels": [],
                "total": 0,
            },
        )
    finally:
        conn.close()


@router.get("/monitor")
async def get_drought_monitor(
    start_date: str | None = Query(None, description="起始日期 (YYYY-MM-DD)"),
    end_date: str | None = Query(None, description="结束日期 (YYYY-MM-DD)"),
    state: str | None = Query(None, description="州名（暂未使用，保留扩展）"),
) -> ApiResponse[list[dict[str, Any]]]:
    """查询 US Drought Monitor 监测数据（按日期透视格式）。

    返回按 week_start 分组的 D0-D4 + None 六级干旱面积百分比数组，
    适配前端 DroughtMonitorChart 堆叠面积图消费。

    Returns:
        [{ date, d0, d1, d2, d3, d4, none, population_affected, area_sqmi, total_area_pct }, ...]
    """
    conn = _get_connection()
    try:
        cur = conn.cursor()

        # 检查表是否存在
        cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='us_drought_monitor'"
        )
        if cur.fetchone() is None:
            return ApiResponse(success=True, data=[])

        where_clauses: list[str] = []
        params: list[Any] = []

        if start_date:
            where_clauses.append("week_start >= ?")
            params.append(start_date)
        if end_date:
            where_clauses.append("week_start <= ?")
            params.append(end_date)

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        cur.execute(
            f"""
            SELECT week_start, drought_level,
                   area_pct, area_sqmi, total_area_pct,
                   population_affected
            FROM us_drought_monitor
            WHERE {where_sql}
            ORDER BY week_start, drought_level
            """,
            params,
        )
        rows = cur.fetchall()

        # 按 week_start 透视：将 drought_level 行转换为列
        date_map: dict[str, dict[str, Any]] = {}
        for row in rows:
            ws = row["week_start"] or ""
            if not ws:
                continue
            if ws not in date_map:
                date_map[ws] = {
                    "date": ws,
                    "d0": 0,
                    "d1": 0,
                    "d2": 0,
                    "d3": 0,
                    "d4": 0,
                    "none": 0,
                    "population_affected": 0,
                    "area_sqmi": 0,
                    "total_area_pct": 0,
                }
            level = (row["drought_level"] or "").upper()
            area_pct = float(row["area_pct"] or 0)
            area_sqmi = float(row["area_sqmi"] or 0)
            total_area_pct = float(row["total_area_pct"] or 0)
            population = int(row["population_affected"] or 0)

            entry = date_map[ws]
            if level == "D0":
                entry["d0"] = area_pct
            elif level == "D1":
                entry["d1"] = area_pct
            elif level == "D2":
                entry["d2"] = area_pct
            elif level == "D3":
                entry["d3"] = area_pct
            elif level == "D4":
                entry["d4"] = area_pct
            elif level == "NONE":
                entry["none"] = area_pct

            # 取最大值（同一日期多条记录时保留最大值）
            if population > entry["population_affected"]:
                entry["population_affected"] = population
            if area_sqmi > entry["area_sqmi"]:
                entry["area_sqmi"] = area_sqmi
            if total_area_pct > entry["total_area_pct"]:
                entry["total_area_pct"] = total_area_pct

        result = sorted(date_map.values(), key=lambda x: x["date"])

        return ApiResponse(success=True, data=result)

    except sqlite3.OperationalError as exc:
        logger.warning("Failed to query drought monitor: %s", exc)
        return ApiResponse(success=True, data=[])
    finally:
        conn.close()
