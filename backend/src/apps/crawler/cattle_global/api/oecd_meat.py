"""OECD 牛肉人均消费量 API —— FastAPI 路由。

提供 OECD-FAO Agricultural Outlook MEAT_CONSUMP 数据查询与采集触发接口。

端点：
  GET    /api/v1/cattle-global/oecd/meat-consumption  — 查询牛肉人均消费量数据
  POST   /api/v1/cattle-global/oecd/fetch             — 触发 OECD 数据采集
"""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.db.engine import get_db

logger = logging.getLogger(__name__)

router = APIRouter(tags=["OECD 牛肉消费"])


def _get_connection() -> sqlite3.Connection:
    """获取 cattle_global.db 的 SQLite 连接。"""
    db_path = str(settings.DB_PATH_CATTLE_GLOBAL)
    conn = sqlite3.connect(db_path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@router.get("/meat-consumption")
async def get_oecd_meat_consumption() -> dict[str, Any]:
    """查询 OECD-FAO 牛肉人均消费量数据（含历史+预测）。

    返回所有 10 个目标国家的 BEEF_AND_VEAL 人均消费量（KG_CAP）。

    Returns:
        {
            "success": true,
            "data": [{country_code, country_name, year, value, is_forecast}, ...],
            "countries": ["USA", "BRA", ...],
            "years": [1990, 1991, ...],
            "total": N
        }
    """
    conn = _get_connection()
    try:
        cur = conn.cursor()

        # 检查表是否存在
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='oecd_meat_consumption'")
        if cur.fetchone() is None:
            return {
                "success": True,
                "data": [],
                "countries": [],
                "years": [],
                "total": 0,
            }

        cur.execute(
            """
            SELECT id, country_code, country_name, year, value, is_forecast, created_at, updated_at
            FROM oecd_meat_consumption
            ORDER BY country_code, year
            """
        )
        rows = cur.fetchall()

        data: list[dict[str, Any]] = []
        countries: set[str] = set()
        years: set[int] = set()
        for row in rows:
            data.append(
                {
                    "id": row["id"],
                    "country_code": row["country_code"],
                    "country_name": row["country_name"],
                    "year": int(row["year"]),
                    "value": float(row["value"]),
                    "is_forecast": bool(row["is_forecast"]),
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            )
            countries.add(row["country_code"])
            years.add(int(row["year"]))

        return {
            "success": True,
            "data": data,
            "countries": sorted(countries),
            "years": sorted(years),
            "total": len(data),
        }

    except sqlite3.OperationalError as exc:
        logger.warning("Failed to query oecd_meat_consumption: %s", exc)
        return {
            "success": True,
            "data": [],
            "countries": [],
            "years": [],
            "total": 0,
        }
    finally:
        conn.close()


@router.post("/fetch")
async def trigger_oecd_fetch(
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """触发 OECD MEAT_CONSUMP 数据采集。

    通过 COLLECTOR_REGISTRY 获取 OecdCollector 并执行 collect()。

    Returns:
        {"success": true, "rows_inserted": N, "message": "..."}
    """
    from backend.src.apps.crawler.cattle_global.infrastructure.collectors import COLLECTOR_REGISTRY

    collector_cls = COLLECTOR_REGISTRY.get("oecd")
    if collector_cls is None:
        return {"success": False, "error": "OECD collector not registered"}

    try:
        collector = collector_cls(db)
        result = await collector.collect(full_refresh=True)
        return {
            "success": result.success,
            "rows_inserted": result.rows_inserted,
            "message": f"Fetched {result.rows_inserted} rows from OECD MEAT_CONSUMP",
        }
    except Exception as exc:
        logger.exception("OECD fetch failed: %s", exc)
        return {"success": False, "error": str(exc)}
