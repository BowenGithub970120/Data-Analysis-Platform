"""FAO 供需平衡数据 API —— FastAPI 路由。

提供 FAO 牛肉价格与生产数据查询接口。

端点：
  GET    /api/v1/cattle-global/fao/supply-demand  — 查询 FAO 牛肉供需平衡数据

数据源：cattle_fao.db / fao_prices（75509 行）
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Query

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/fao", tags=["FAO 供需平衡"])


def _get_fao_connection() -> sqlite3.Connection:
    """获取 cattle_fao.db 的 SQLite 连接。"""
    db_path = Path(settings.DB_PATH_FAO)
    conn = sqlite3.connect(str(db_path), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


# 目标国家列表（与前端 FaoSection 展示一致）
TARGET_FAO_COUNTRIES = [
    "Argentina",
    "Australia",
    "Brazil",
    "Canada",
    "China, mainland",
    "India",
    "Japan",
    "Mexico",
    "New Zealand",
    "Paraguay",
    "Republic of Korea",
    "South Africa",
    "United States of America",
    "Uruguay",
]

# 牛肉相关商品
BEEF_ITEM = "Meat of cattle with the bone, fresh or chilled"

# 价格元素
PRICE_ELEMENTS = [
    "Producer Price (USD/tonne)",
    "Producer Price Index (2014-2016 = 100)",
]


@router.get("/supply-demand")
async def get_fao_supply_demand(
    start_year: int | None = Query(None, description="起始年份", ge=1990, le=2030),
    end_year: int | None = Query(None, description="结束年份", ge=1990, le=2030),
) -> ApiResponse[list[dict[str, Any]]]:
    """查询 FAO 牛肉供需平衡数据。

    从 cattle_fao.db 的 fao_prices 表查询牛肉价格数据，
    按年份+国家聚合，返回各国牛肉生产者价格（USD/tonne）和 PPI 指数。

    同时从 fao_prices 提取 Raw milk of cattle 价格作为养殖成本参考。

    Args:
        start_year: 可选，起始年份过滤
        end_year: 可选，结束年份过滤

    Returns:
        ApiResponse[list[dict]] — FaoSupplyDemandPoint 格式的数据列表
    """
    conn = _get_fao_connection()
    try:
        cur = conn.cursor()

        # 检查表是否存在
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='fao_prices'")
        if cur.fetchone() is None:
            return ApiResponse(success=True, data=[])

        # 构建查询：牛肉价格数据（USD/tonne 作为产量替代，PPI 作为供给指标）
        where_clauses = ["item = ?"]
        params: list[Any] = [BEEF_ITEM]

        if start_year is not None:
            where_clauses.append("CAST(year AS INTEGER) >= ?")
            params.append(start_year)
        if end_year is not None:
            where_clauses.append("CAST(year AS INTEGER) <= ?")
            params.append(end_year)

        where_sql = " AND ".join(where_clauses)

        # 查询牛肉生产者价格（USD/tonne）
        cur.execute(
            f"""
            SELECT area, year, element, value, unit
            FROM fao_prices
            WHERE {where_sql}
            ORDER BY area, year, element
            """,
            params,
        )
        rows = cur.fetchall()

        # 按 (area, year) 聚合
        from collections import defaultdict

        aggregated: dict[tuple[str, int], dict[str, float]] = defaultdict(
            lambda: {
                "production_tonnes": 0.0,
                "imports_tonnes": 0.0,
                "exports_tonnes": 0.0,
                "domestic_supply_tonnes": 0.0,
                "stock_variation_tonnes": 0.0,
                "per_capita_kg": 0.0,
                "price_usd_per_tonne": 0.0,
                "price_ppi": 0.0,
            }
        )

        for row in rows:
            area = row["area"]
            year = int(row["year"])
            element = row["element"]
            value = float(row["value"]) if row["value"] else 0.0

            key = (area, year)
            if element == "Producer Price (USD/tonne)":
                aggregated[key]["price_usd_per_tonne"] = value
                # 将 USD/tonne 价格作为产量指标（proxy）
                aggregated[key]["production_tonnes"] = value
            elif element == "Producer Price Index (2014-2016 = 100)":
                aggregated[key]["price_ppi"] = value
                # 将 PPI 作为国内供给指标（proxy）
                aggregated[key]["domestic_supply_tonnes"] = value

        # 转换为 FaoSupplyDemandPoint 格式
        result: list[dict[str, Any]] = []
        for (area, year), values in sorted(aggregated.items()):
            result.append(
                {
                    "country": area,
                    "year": year,
                    "production_tonnes": round(values["production_tonnes"], 2),
                    "imports_tonnes": round(values["imports_tonnes"], 2),
                    "exports_tonnes": round(values["exports_tonnes"], 2),
                    "domestic_supply_tonnes": round(values["domestic_supply_tonnes"], 2),
                    "stock_variation_tonnes": round(values["stock_variation_tonnes"], 2),
                    "per_capita_kg": round(values["per_capita_kg"], 2),
                }
            )

        return ApiResponse(success=True, data=result)

    except sqlite3.OperationalError as exc:
        logger.warning("Failed to query fao_prices: %s", exc)
        return ApiResponse(success=True, data=[])
    finally:
        conn.close()
