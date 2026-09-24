"""加拿大牛产业数据 API —— FastAPI 路由。

提供加拿大联邦屠宰 / 存栏 / 价格等 8 个只读数据端点。
从 data/cattle_global/cattle_canada.db 读取已验证表，绝不触碰错位/未验证表。

端点（统一返回 ApiResponse(success=True, data={"data": [...]})）：
  GET /api/v1/cattle-global/canada/slaughter/weekly?date_start&date_end
  GET /api/v1/cattle-global/canada/slaughter/monthly?date_start&date_end
  GET /api/v1/cattle-global/canada/inventory
  GET /api/v1/cattle-global/canada/farm-prices
  GET /api/v1/cattle-global/canada/livestock-value
  GET /api/v1/cattle-global/canada/supply-disposition
  GET /api/v1/cattle-global/canada/farm-meat-production
  GET /api/v1/cattle-global/canada/frozen-stocks
"""

from __future__ import annotations

import logging
import os
import sqlite3
from typing import Any

from fastapi import APIRouter, Query

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.shared.common.sql_helpers import safe_table_name
from backend.src.shared.core.paths import PROJECT_ROOT

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/canada", tags=["Canada 加拿大牛产业数据"])

# DB 路径：相对于项目根目录（与 secex_router.py 同风格）
_PROJECT_ROOT = PROJECT_ROOT  # api/canada_router.py → 项目根
_DB_PATH = str(_PROJECT_ROOT / "data" / "cattle_global" / "cattle_canada.db")


def _get_db_path() -> str:
    """获取加拿大数据库路径，优先使用环境变量。"""
    env_path = os.environ.get("CATTLE_CANADA_DB_PATH")
    if env_path and os.path.isfile(env_path):
        return env_path
    if os.path.isfile(_DB_PATH):
        return _DB_PATH
    raise FileNotFoundError(f"加拿大数据库未找到: {_DB_PATH}")


def _query(table: str, select_sql: str, params: list[Any]) -> ApiResponse[dict[str, Any]]:
    """执行只读查询并统一包装响应。"""
    safe_table_name(table)  # 表名防御校验（当前调用点均为字面量，防未来误用拼入动态值）
    try:
        db_path = _get_db_path()
    except FileNotFoundError as e:
        return ApiResponse(success=False, data={"data": []}, error=str(e))
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(f"SELECT {select_sql} FROM {table}", params)
        rows: list[dict[str, Any]] = [dict(r) for r in cur.fetchall()]
        conn.close()
        return ApiResponse(success=True, data={"data": rows})
    except Exception as exc:
        logger.exception("Canada %s 查询失败", table)
        return ApiResponse(success=False, data={"data": []}, error=str(exc))


@router.get("/slaughter/weekly")
async def canada_slaughter_weekly(
    date_start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    date_end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
) -> ApiResponse[dict[str, Any]]:
    """加拿大联邦周度屠宰数据（canada_federal_slaughter_weekly）。"""
    where: list[str] = []
    params: list[Any] = []
    if date_start:
        where.append("end_dt >= ?")
        params.append(date_start)
    if date_end:
        where.append("end_dt <= ?")
        params.append(date_end)
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""
    select = "end_dt AS date, end_dt, commodity_en AS commodity, category_en AS category, head_count"
    return _query("canada_federal_slaughter_weekly", select + where_sql, params)


@router.get("/slaughter/monthly")
async def canada_slaughter_monthly(
    date_start: str | None = Query(None, description="起始月份（YYYY-MM）"),
    date_end: str | None = Query(None, description="结束月份（YYYY-MM）"),
) -> ApiResponse[dict[str, Any]]:
    """加拿大联邦月度屠宰数据（canada_federal_slaughter_monthly）。"""
    where: list[str] = []
    params: list[Any] = []
    if date_start:
        where.append("month >= ?")
        params.append(date_start)
    if date_end:
        where.append("month <= ?")
        params.append(date_end)
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""
    select = "month AS date, month, commodity_en AS commodity, category_en AS category, head_count, week_count"
    return _query("canada_federal_slaughter_monthly", select + where_sql, params)


@router.get("/inventory")
async def canada_inventory() -> ApiResponse[dict[str, Any]]:
    """加拿大统计局牛存栏数据（cattle_inventory，原 statcan_cattle_inventory 已合并）。"""
    select = "REF_DATE AS date, GEO AS geo, Livestock AS livestock, Survey_date AS survey_date, Farm_type AS farm_type, value"
    return _query("cattle_inventory", select)


@router.get("/farm-prices")
async def canada_farm_prices() -> ApiResponse[dict[str, Any]]:
    """加拿大农场产品价格（farm_prices，原 statcan_farm_product_prices 已合并）。"""
    select = "REF_DATE AS date, Farm_products AS product, UOM AS uom, value"
    return _query("farm_prices", select)


@router.get("/livestock-value")
async def canada_livestock_value() -> ApiResponse[dict[str, Any]]:
    """加拿大牲畜单位价值（livestock_value_head）。"""
    select = "REF_DATE AS date, Livestock AS livestock, value"
    return _query("livestock_value_head", select)


@router.get("/supply-disposition")
async def canada_supply_disposition() -> ApiResponse[dict[str, Any]]:
    """加拿大牛供给与分配（cattle_supply_disp，原 statcan_cattle_supply_disp 已合并）。"""
    select = "REF_DATE AS date, Supply_and_disposition_of_cattle AS item, Survey_date AS survey_date, value"
    return _query("cattle_supply_disp", select)


@router.get("/farm-meat-production")
async def canada_farm_meat_production() -> ApiResponse[dict[str, Any]]:
    """加拿大农场肉类产量估计（cattle_farm_meat_prod）。"""
    select = "REF_DATE AS date, Livestock AS livestock, Livestock_estimates AS estimates, value"
    return _query("cattle_farm_meat_prod", select)


@router.get("/frozen-stocks")
async def canada_frozen_stocks() -> ApiResponse[dict[str, Any]]:
    """加拿大冷冻肉库存（frozen_meat_stocks）。"""
    select = "REF_DATE AS date, Type_of_meat AS type, value"
    return _query("frozen_meat_stocks", select)


# ━━━ 高量表面表专用端点（2026-09-02 端到端审计补） ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 下列 2 张表行数最大（farm_prices 35 万 / cattle_inventory 15 万），
# 此前仅能经通用 /data/canada/{table} 访问；现补专用端点，与前端字段约定对齐。


@router.get("/farm-prices-raw")
async def canada_farm_prices_raw() -> ApiResponse[dict[str, Any]]:
    """加拿大农场产品价格原始明细（farm_prices，最大表 35 万行）。"""
    select = "REF_DATE AS date, GEO AS geo, Farm_products AS product, UOM AS uom, value"
    return _query("farm_prices", select)


@router.get("/cattle-inventory")
async def canada_cattle_inventory() -> ApiResponse[dict[str, Any]]:
    """加拿大牛存栏明细（cattle_inventory，15 万行）。"""
    select = (
        "REF_DATE AS date, GEO AS geo, Livestock AS livestock, "
        "Survey_date AS survey_date, Farm_type AS farm_type, value"
    )
    return _query("cattle_inventory", select)
