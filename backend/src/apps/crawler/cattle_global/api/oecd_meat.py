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
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.db.engine import get_db
from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.apps.crawler.cattle_global.application.handlers.oecd_meat_handler import (
    OecdMeatHandler,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["OECD 牛肉消费"])

_oecd_meat_handler = OecdMeatHandler()


class OecdMeatData(BaseModel):
    """OECD 牛肉人均消费量数据容器。"""

    records: list[dict[str, Any]] = Field(default_factory=list)
    countries: list[str] = Field(default_factory=list)
    years: list[int] = Field(default_factory=list)
    total: int = 0


def _get_connection() -> sqlite3.Connection:
    """获取 cattle_global.db 的 SQLite 连接。"""
    db_path = str(settings.DB_PATH_CATTLE_GLOBAL)
    conn = sqlite3.connect(db_path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@router.get("/meat-consumption")
async def get_oecd_meat_consumption() -> ApiResponse[OecdMeatData]:
    """查询 OECD-FAO 牛肉人均消费量数据（含历史+预测）。

    返回所有 10 个目标国家的 BEEF_AND_VEAL 人均消费量（KG_CAP）。

    Returns:
        ApiResponse[OecdMeatData] with records, countries, years, total
    """
    conn = _get_connection()
    try:
        cur = conn.cursor()

        # 检查表是否存在
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='oecd_meat_consumption'")
        if cur.fetchone() is None:
            return ApiResponse(
                success=True,
                data=OecdMeatData(records=[], countries=[], years=[], total=0),
            )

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

        return ApiResponse(
            success=True,
            data=OecdMeatData(
                records=data,
                countries=sorted(countries),
                years=sorted(years),
                total=len(data),
            ),
        )

    except sqlite3.OperationalError as exc:
        logger.warning("Failed to query oecd_meat_consumption: %s", exc)
        return ApiResponse(
            success=True,
            data=OecdMeatData(records=[], countries=[], years=[], total=0),
        )
    finally:
        conn.close()


@router.post("/fetch")
async def trigger_oecd_fetch(
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, Any]]:
    """触发 OECD MEAT_CONSUMP 数据采集。

    通过 OecdMeatHandler 委托领域服务执行采集。

    Returns:
        ApiResponse with rows_inserted and message.
    """
    result = await _oecd_meat_handler.handle_fetch(db)

    if not result["success"]:
        return ApiResponse(
            success=False,
            data=None,
            error=result.get("error", "OECD fetch failed"),
        )

    return ApiResponse(
        success=True,
        data={
            "rows_inserted": result.get("rows_fetched", 0),
            "message": f"Fetched {result.get('rows_fetched', 0)} rows from OECD MEAT_CONSUMP",
        },
    )
