"""Phase 1 气候额外数据 API 路由

为前端 Section 提供已有数据源（CFTC/NASS/PDSI/SPEI/NDVI）的查询端点。

数据源：
  - cattle_climate.db / cftc_cot        → CFTC COT 持仓报告
  - cattle_climate.db / nass_pasture_condition → NASS 牧场状况
  - cattle_climate.db / nass_crop_progress     → NASS 作物进度
  - cattle_climate.db / us_pdsi_state    → PDSI 干旱指数
  - cattle_climate.db / pasture_spei     → SPEI 标准化降水蒸散指数
  - cattle_climate.db / pasture_ndvi     → NDVI 牧区植被指数

端点（父 router 前缀 /api/v1/cattle-global）：
  GET /climate/cftc-cot       → CFTC COT 持仓数据
  GET /climate/nass-pasture   → NASS 牧场状况
  GET /climate/nass-crop      → NASS 作物进度
  GET /climate/pdsi           → PDSI 干旱指数
  GET /climate/spei           → SPEI 数据
  GET /climate/ndvi           → NDVI 数据
"""

from __future__ import annotations

import logging
import sqlite3
import os
from typing import Any

from fastapi import APIRouter, HTTPException, Query

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/climate", tags=["Cattle Global 气候额外数据"])

# ── DB 路径 ──
_CLIMATE_DB_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "..", "..", "..", "db", "cattle_climate.db"
)

# 规范化 DB 路径
_CLIMATE_DB_PATH = os.path.abspath(_CLIMATE_DB_PATH)


def _resolve_db_path() -> str:
    """解析 climate DB 路径，支持多种位置回退。"""
    candidates = [
        _CLIMATE_DB_PATH,
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "db", "cattle_climate.db"),
    ]
    # 也尝试从当前工作目录找
    for root, _, files in os.walk(os.getcwd()):
        if "cattle_climate.db" in files and "cattle_global" in root:
            candidates.insert(0, os.path.join(root, "cattle_climate.db"))
            break

    for p in candidates:
        p = os.path.abspath(p)
        if os.path.exists(p):
            return p

    # 返回默认路径（让 sqlite 报错）
    return os.path.abspath(_CLIMATE_DB_PATH)


def _query_db(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    """执行只读查询并返回字典列表。"""
    db_path = _resolve_db_path()
    if not os.path.exists(db_path):
        logger.warning("Climate DB not found at %s", db_path)
        return []

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.execute(sql, params)
        return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════════════════
# CFTC COT 持仓报告
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/cftc-cot")
async def get_cftc_cot(
    commodity: str | None = Query(None, description="商品代码: live_cattle | feeder_cattle"),
    start: str | None = Query(None, description="起始日期 YYYY-MM-DD"),
    end: str | None = Query(None, description="结束日期 YYYY-MM-DD"),
) -> dict[str, Any]:
    """获取 CFTC COT 持仓报告数据。

    Returns:
        {
            success: true,
            data: {
                liveCattle: [{report_date, managed_money_long, managed_money_short, ...}],
                feederCattle: [{...}]
            }
        }
    """
    commodity_map = {
        "live_cattle": "057642",
        "feeder_cattle": "061641",
    }

    result: dict[str, list[dict]] = {}

    for name, code in commodity_map.items():
        if commodity and commodity != name:
            continue

        where = ["commodity_code = ?"]
        params: list[Any] = [code]
        if start:
            where.append("report_date >= ?")
            params.append(start)
        if end:
            where.append("report_date <= ?")
            params.append(end)

        sql = f"""
            SELECT report_date, commodity_code, commodity_name,
                   managed_money_long, managed_money_short,
                   prod_merc_long, prod_merc_short,
                   other_rept_long, other_rept_short,
                   nonrept_long, nonrept_short
            FROM cftc_cot
            WHERE {' AND '.join(where)}
            ORDER BY report_date ASC
        """
        rows = _query_db(sql, tuple(params))
        result[name] = rows

    # 如果指定了单个 commodity，直接返回对应数组
    if commodity and commodity in result:
        return {"success": True, "data": result[commodity]}

    return {"success": True, "data": result}


# ═══════════════════════════════════════════════════════════════════════════
# NASS 牧场状况
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/nass-pasture")
async def get_nass_pasture(
    states: str | None = Query(None, description="州代码，逗号分隔（如 TX,NE,KS）"),
    start: str | None = Query(None, description="起始年份 YYYY"),
    end: str | None = Query(None, description="结束年份 YYYY"),
) -> dict[str, Any]:
    """获取 NASS 牧场状况数据。

    Returns:
        {
            success: true,
            data: [{state_code, state_name, year, week_ending, condition_class, value}]
        }
    """
    where = ["1=1"]
    params: list[Any] = []

    if states:
        state_list = [s.strip().upper() for s in states.split(",") if s.strip()]
        placeholders = ",".join("?" for _ in state_list)
        where.append(f"state_code IN ({placeholders})")
        params.extend(state_list)

    if start:
        where.append("year >= ?")
        params.append(int(start))
    if end:
        where.append("year <= ?")
        params.append(int(end))

    sql = f"""
        SELECT state_code, state_name, year, week_ending,
               condition_class, value
        FROM nass_pasture_condition
        WHERE {' AND '.join(where)}
        ORDER BY year ASC, week_ending ASC, condition_class ASC
    """
    rows = _query_db(sql, tuple(params))
    return {"success": True, "data": rows}


# ═══════════════════════════════════════════════════════════════════════════
# NASS 作物进度
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/nass-crop")
async def get_nass_crop_progress(
    commodity: str | None = Query(None, description="作物: CORN | SOYBEANS"),
    stage: str | None = Query(None, description="阶段: PLANTED | EMERGED | GOODEX"),
    states: str | None = Query(None, description="州代码，逗号分隔"),
    start: str | None = Query(None, description="起始年份"),
    end: str | None = Query(None, description="结束年份"),
) -> dict[str, Any]:
    """获取 NASS 作物进度数据。

    Returns:
        {
            success: true,
            data: [{commodity, state_code, state_name, year, week_ending, stage, value}]
        }
    """
    where = ["1=1"]
    params: list[Any] = []

    if commodity:
        where.append("commodity = ?")
        params.append(commodity.upper())

    if stage:
        where.append("stage = ?")
        params.append(stage.upper())

    if states:
        state_list = [s.strip().upper() for s in states.split(",") if s.strip()]
        placeholders = ",".join("?" for _ in state_list)
        where.append(f"state_code IN ({placeholders})")
        params.extend(state_list)

    if start:
        where.append("year >= ?")
        params.append(int(start))
    if end:
        where.append("year <= ?")
        params.append(int(end))

    sql = f"""
        SELECT commodity, state_code, state_name, year, week_ending,
               stage, value
        FROM nass_crop_progress
        WHERE {' AND '.join(where)}
        ORDER BY year ASC, week_ending ASC, stage ASC
    """
    rows = _query_db(sql, tuple(params))
    return {"success": True, "data": rows}


# ═══════════════════════════════════════════════════════════════════════════
# PDSI 干旱指数
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/pdsi")
async def get_pdsi(
    states: str | None = Query(None, description="州代码，逗号分隔"),
    start: str | None = Query(None, description="起始年份"),
    end: str | None = Query(None, description="结束年份"),
) -> dict[str, Any]:
    """获取 PDSI 干旱指数数据。

    Returns:
        {
            success: true,
            data: [{state, year, month, pdsi, date}]
        }
    """
    where = ["1=1"]
    params: list[Any] = []

    if states:
        state_list = [s.strip().upper() for s in states.split(",") if s.strip()]
        placeholders = ",".join("?" for _ in state_list)
        where.append(f"state IN ({placeholders})")
        params.extend(state_list)

    if start:
        where.append("year >= ?")
        params.append(int(start))
    if end:
        where.append("year <= ?")
        params.append(int(end))

    sql = f"""
        SELECT state, year, month, pdsi,
               (year || '-' || substr('0' || month, -2) || '-01') AS date
        FROM us_pdsi_state
        WHERE {' AND '.join(where)}
        ORDER BY year ASC, month ASC
    """
    rows = _query_db(sql, tuple(params))
    return {"success": True, "data": rows}


# ═══════════════════════════════════════════════════════════════════════════
# SPEI 标准化降水蒸散指数
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/spei")
async def get_spei(
    regions: str | None = Query(None, description="牧区名，逗号分隔"),
    start: str | None = Query(None, description="起始年份"),
    end: str | None = Query(None, description="结束年份"),
) -> dict[str, Any]:
    """获取 SPEI 标准化降水蒸散指数数据。

    Returns:
        {
            success: true,
            data: [{region, year, month, spei, date}]
        }
    """
    where = ["1=1"]
    params: list[Any] = []

    if regions:
        region_list = [r.strip() for r in regions.split(",") if r.strip()]
        placeholders = ",".join("?" for _ in region_list)
        where.append(f"region IN ({placeholders})")
        params.extend(region_list)

    if start:
        where.append("year >= ?")
        params.append(int(start))
    if end:
        where.append("year <= ?")
        params.append(int(end))

    sql = f"""
        SELECT region, year, month, spei,
               (year || '-' || substr('0' || month, -2) || '-01') AS date
        FROM pasture_spei
        WHERE {' AND '.join(where)}
        ORDER BY year ASC, month ASC
    """
    rows = _query_db(sql, tuple(params))
    return {"success": True, "data": rows}


# ═══════════════════════════════════════════════════════════════════════════
# NDVI 牧区植被指数
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/ndvi")
async def get_ndvi(
    regions: str | None = Query(None, description="牧区名，逗号分隔"),
    start: str | None = Query(None, description="起始年份"),
    end: str | None = Query(None, description="结束年份"),
) -> dict[str, Any]:
    """获取 NDVI 牧区植被指数数据。

    Returns:
        {
            success: true,
            data: [{region, year, month, gwetprof, evland, t2m, date}]
        }
    """
    where = ["1=1"]
    params: list[Any] = []

    if regions:
        region_list = [r.strip() for r in regions.split(",") if r.strip()]
        placeholders = ",".join("?" for _ in region_list)
        where.append(f"region IN ({placeholders})")
        params.extend(region_list)

    if start:
        where.append("year >= ?")
        params.append(int(start))
    if end:
        where.append("year <= ?")
        params.append(int(end))

    sql = f"""
        SELECT region, year, month, gwetprof, evland, t2m,
               (year || '-' || substr('0' || month, -2) || '-01') AS date
        FROM pasture_ndvi
        WHERE {' AND '.join(where)}
        ORDER BY year ASC, month ASC
    """
    rows = _query_db(sql, tuple(params))
    return {"success": True, "data": rows}
