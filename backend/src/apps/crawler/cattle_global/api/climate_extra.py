"""Phase 1 气候额外数据 API 路由

为前端 Section 提供已有数据源（CFTC/NASS/PDSI/SPEI/土壤湿度）的查询端点。

数据源：
  - cattle_usa.db / cftc_cot            → CFTC COT 持仓报告
  - cattle_usa.db / nass_crop_progress  → NASS 作物进度
  - cattle_climate.db / us_pdsi_state    → PDSI 干旱指数
  - cattle_climate.db / pasture_spei     → SPEI 标准化降水蒸散指数
  - cattle_climate.db / pasture_soil_moisture     → 牧区土壤湿度/旱情 (NASA POWER GWETPROF, 真实)

端点（父 router 前缀 /api/v1/cattle-global）：
  GET /climate/cftc-cot       → CFTC COT 持仓数据
  GET /climate/nass-crop      → NASS 作物进度
  GET /climate/pdsi           → PDSI 干旱指数
  GET /climate/spei           → SPEI 数据
  GET /climate/soil-moisture   → 牧区土壤湿度/旱情 (NASA POWER GWETPROF)
"""

from __future__ import annotations

import logging
import os
import sqlite3
from typing import Any

from fastapi import APIRouter, Query

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/climate", tags=["Cattle Global 气候额外数据"])


def _resolve_db_path(source: str | None = None) -> str:
    """解析 DB 路径，通过 settings.DB_PATHS 按数据源名称查找。

    向后兼容：未指定 source 时默认使用 settings.DB_PATH_CLIMATE。
    """
    from pathlib import Path

    if source:
        # 通过 DB_PATHS 映射查找（如 nass_pasture_crop → cattle_usa.db）
        # 注意：cftc_cot / nass_pasture_crop / nass_crop_progress 真实表位于 cattle_usa.db，
        # 由 config.DB_PATHS 经 source= 映射回 usa，并非默认 climate.db。
        configured = str(settings.DB_PATHS.get(source, settings.DB_PATH_CLIMATE))
    else:
        # 默认分支走 cattle_climate.db。cftc_cot 等跨库源必须显式传 source= 才能命中 cattle_usa.db。
        configured = str(settings.DB_PATH_CLIMATE)

    if Path(configured).exists():
        return configured

    # 回退：os.walk 查找（兼容旧路径）
    for root, _, files in os.walk(os.getcwd()):
        if "cattle_climate.db" in files and "cattle_global" in root:
            return os.path.join(root, "cattle_climate.db")

    return configured


# 表结构定义：当表不存在时自动创建（避免 no such table 500 错误）
#
# ⚠️ 这里的 DDL 是「读取侧兜底」，**权威定义在各 adapter 的写入侧**。两者必须逐列一致，
# 否则会造出「同库同表两种结构」——谁先跑谁定 schema，后跑方的 `CREATE TABLE IF NOT
# EXISTS` 静默变成空操作，紧接着 INSERT 就会报 `table X has no column named Y`。
# 历史事故：`pasture_spei` 这里曾少了 `pet` / `water_balance` 两列（2026-09-24 修）。
#
# 门禁：`backend/scripts/ddl_drift_check.py`（`npm run gate:ddl`）会拿真实库列集比对，
# 新增漂移会直接失败。改动这里之前先确认写入侧的权威 DDL。
_TABLE_DEFS: dict[str, str] = {
    "cftc_cot": """
        CREATE TABLE IF NOT EXISTS cftc_cot (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            report_date TEXT NOT NULL,
            commodity_code TEXT NOT NULL,
            commodity_name TEXT,
            report_type TEXT NOT NULL DEFAULT 'FutOnly',
            source_report TEXT NOT NULL DEFAULT 'disaggregated',
            prod_merc_long REAL,
            prod_merc_short REAL,
            managed_money_long REAL,
            managed_money_short REAL,
            managed_money_spread REAL,
            other_rept_long REAL,
            other_rept_short REAL,
            total_long REAL,
            total_short REAL,
            open_interest REAL,
            change_oi REAL,
            conc_gross_le4_long REAL,
            conc_gross_se4_short REAL,
            UNIQUE(report_date, commodity_code, report_type, source_report)
        )
    """,
    "nass_crop_progress": """
        CREATE TABLE IF NOT EXISTS nass_crop_progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            commodity TEXT NOT NULL,
            state_code TEXT NOT NULL,
            state_name TEXT,
            year INTEGER NOT NULL,
            week_ending TEXT,
            stage TEXT NOT NULL,
            value REAL,
            UNIQUE(commodity, state_code, year, week_ending, stage)
        )
    """,
    "us_pdsi_state": """
        CREATE TABLE IF NOT EXISTS us_pdsi_state (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            state_code TEXT NOT NULL,
            state_name TEXT,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            pdsi REAL,
            UNIQUE(state_code, year, month)
        )
    """,
    "pasture_spei": """
        CREATE TABLE IF NOT EXISTS pasture_spei (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT NOT NULL,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            spei REAL,
            pet REAL,
            water_balance REAL,
            UNIQUE(region, year, month)
        )
    """,
    "pasture_soil_moisture": """
        CREATE TABLE IF NOT EXISTS pasture_soil_moisture (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            region TEXT NOT NULL,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            soil_moisture REAL,
            evapotranspiration REAL,
            temp REAL,
            UNIQUE(region, year, month)
        )
    """,
}


def _ensure_tables(db_path: str, table_names: list[str]) -> None:
    """确保目标表存在（无副作用，已存在则跳过）。"""
    conn = sqlite3.connect(db_path)
    try:
        for name in table_names:
            ddl = _TABLE_DEFS.get(name)
            if ddl:
                conn.execute(ddl)
        conn.commit()
    finally:
        conn.close()


def _migrate_cftc_cot_schema(db_path: str) -> None:
    """为旧版 cftc_cot 表添加可能缺失的列。

    旧表可能缺少 C1 新增的 7 个字段：
    managed_money_spread, open_interest, change_oi,
    conc_gross_le4_long, conc_gross_se4_short, report_type, source_report
    """
    if not os.path.exists(db_path):
        return

    conn = sqlite3.connect(db_path)
    try:
        cur = conn.execute("PRAGMA table_info(cftc_cot)")
        existing_cols = {row[1] for row in cur.fetchall()}

        migrations = [
            ("managed_money_spread", "REAL"),
            ("open_interest", "REAL"),
            ("change_oi", "REAL"),
            ("conc_gross_le4_long", "REAL"),
            ("conc_gross_se4_short", "REAL"),
            ("report_type", "TEXT NOT NULL DEFAULT 'FutOnly'"),
            ("source_report", "TEXT NOT NULL DEFAULT 'disaggregated'"),
        ]

        for col_name, col_def in migrations:
            if col_name not in existing_cols:
                try:
                    conn.execute(f"ALTER TABLE cftc_cot ADD COLUMN {col_name} {col_def}")  # nosec: col_name/col_def from hardcoded list
                    logger.info("CFTC COT migration: added column %s", col_name)
                except Exception as exc:
                    logger.warning("CFTC COT migration: failed to add column %s: %s", col_name, exc)
        conn.commit()
    finally:
        conn.close()


def _query_db(sql: str, params: tuple = (), source: str | None = None) -> list[dict[str, Any]]:
    """执行只读查询并返回字典列表。

    会自动确保查询涉及的表存在（避免 no such table 500 错误）。

    Args:
        sql: SQL 查询语句
        params: 查询参数
        source: 数据源名称（如 "nass_pasture_crop"），用于解析 DB 路径。
                未指定时默认使用 settings.DB_PATH_CLIMATE。
    """
    import re

    db_path = _resolve_db_path(source)
    if not os.path.exists(db_path):
        logger.warning("DB not found at %s (source=%s)", db_path, source or "climate")
        return []

    # 提取 SQL 中的表名并确保表存在
    table_matches = re.findall(r"\bFROM\s+(\w+)", sql, re.IGNORECASE)
    table_matches += re.findall(r"\bJOIN\s+(\w+)", sql, re.IGNORECASE)
    _ensure_tables(db_path, table_matches)

    # 对 cftc_cot 表自动执行 schema 迁移（补充旧表缺失的列）
    if "cftc_cot" in table_matches:
        _migrate_cftc_cot_schema(db_path)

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
) -> ApiResponse[Any]:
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
        "live_cattle": "057",
        "feeder_cattle": "061",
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
                   managed_money_spread,
                   prod_merc_long, prod_merc_short,
                   other_rept_long, other_rept_short,
                   total_long, total_short,
                   open_interest, change_oi,
                   conc_gross_le4_long, conc_gross_se4_short,
                   report_type, source_report
            FROM cftc_cot
            WHERE {" AND ".join(where)}
            ORDER BY report_date ASC
        """
        # source="cftc_cot" → 经 config.DB_PATHS 映射解析到 cattle_usa.db（非默认 climate.db）
        rows = _query_db(sql, tuple(params), source="cftc_cot")
        result[name] = rows

    # 如果指定了单个 commodity，直接返回对应数组
    if commodity and commodity in result:
        return ApiResponse(success=True, data=result[commodity])

    return ApiResponse(success=True, data=result)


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
) -> ApiResponse[list[dict[str, Any]]]:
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

    if start is not None and str(start):
        where.append("year >= ?")
        params.append(int(str(start)))
    if end is not None and str(end):
        where.append("year <= ?")
        params.append(int(str(end)))

    sql = f"""
        SELECT commodity, state_code, state_name, year, week_ending,
               stage, value
        FROM nass_crop_progress
        WHERE {" AND ".join(where)}
        ORDER BY year ASC, week_ending ASC, stage ASC
    """
    # source="nass_pasture_crop" → 经 config.DB_PATHS 映射解析到 cattle_usa.db（非默认 climate.db）
    rows = _query_db(sql, tuple(params), source="nass_pasture_crop")
    return ApiResponse(success=True, data=rows)


# ═══════════════════════════════════════════════════════════════════════════
# PDSI 干旱指数
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/pdsi")
async def get_pdsi(
    states: str | None = Query(None, description="州代码，逗号分隔"),
    start: str | None = Query(None, description="起始年份"),
    end: str | None = Query(None, description="结束年份"),
) -> ApiResponse[list[dict[str, Any]]]:
    """获取 PDSI 干旱指数数据。

    Returns:
        {
            success: true,
            data: [{state, year, month, pdsi, date}]
        }
    """
    where = ["1=1"]
    params: list[Any] = []

    if states is not None and str(states):
        states_str = str(states)
        state_list = [s.strip().upper() for s in states_str.split(",") if s.strip()]
        placeholders = ",".join("?" for _ in state_list)
        where.append(f"state_code IN ({placeholders})")
        params.extend(state_list)

    if start is not None and str(start):
        where.append("year >= ?")
        params.append(int(str(start)))
    if end is not None and str(end):
        where.append("year <= ?")
        params.append(int(str(end)))

    sql = f"""
        SELECT state_name AS state, year, month, pdsi,
               (year || '-' || substr('0' || month, -2) || '-01') AS date
        FROM us_pdsi_state
        WHERE {" AND ".join(where)}
        ORDER BY year ASC, month ASC
    """
    rows = _query_db(sql, tuple(params))
    return ApiResponse(success=True, data=rows)


# ═══════════════════════════════════════════════════════════════════════════
# SPEI 标准化降水蒸散指数
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/spei")
async def get_spei(
    regions: str | None = Query(None, description="牧区名，逗号分隔"),
    start: str | None = Query(None, description="起始年份"),
    end: str | None = Query(None, description="结束年份"),
) -> ApiResponse[list[dict[str, Any]]]:
    """获取 SPEI 标准化降水蒸散指数数据。

    Returns:
        {
            success: true,
            data: [{region, year, month, spei, date}]
        }
    """
    where = ["1=1"]
    params: list[Any] = []

    if regions is not None and str(regions):
        regions_str = str(regions)
        region_list = [r.strip() for r in regions_str.split(",") if r.strip()]
        placeholders = ",".join("?" for _ in region_list)
        where.append(f"region IN ({placeholders})")
        params.extend(region_list)

    if start is not None and str(start):
        where.append("year >= ?")
        params.append(int(str(start)))
    if end is not None and str(end):
        where.append("year <= ?")
        params.append(int(str(end)))

    sql = f"""
        SELECT region, year, month, spei,
               (year || '-' || substr('0' || month, -2) || '-01') AS date
        FROM pasture_spei
        WHERE {" AND ".join(where)}
        ORDER BY year ASC, month ASC
    """
    rows = _query_db(sql, tuple(params))
    return ApiResponse(success=True, data=rows)


# ═══════════════════════════════════════════════════════════════════════════
# 牧区土壤湿度/旱情 (pasture_soil_moisture)
# ═══════════════════════════════════════════════════════════════════════════


@router.get("/soil-moisture")
async def get_pasture_soil_moisture(
    regions: str | None = Query(None, description="牧区名，逗号分隔"),
    start: str | None = Query(None, description="起始年份"),
    end: str | None = Query(None, description="结束年份"),
) -> ApiResponse[list[dict[str, Any]]]:
    """获取牧区土壤湿度/旱情数据（NASA POWER GWETPROF 真实土壤湿度）。

    Returns:
        {
            success: true,
            data: [{region, year, month, gwetprof, evland, t2m, date}]
        }
    """
    where = ["1=1"]
    params: list[Any] = []

    if regions is not None and str(regions):
        regions_str = str(regions)
        region_list = [r.strip() for r in regions_str.split(",") if r.strip()]
        placeholders = ",".join("?" for _ in region_list)
        where.append(f"region IN ({placeholders})")
        params.extend(region_list)

    if start is not None and str(start):
        where.append("year >= ?")
        params.append(int(str(start)))
    if end is not None and str(end):
        where.append("year <= ?")
        params.append(int(str(end)))

    sql = f"""
        SELECT region, year, month,
               soil_moisture AS gwetprof,
               evapotranspiration AS evland,
               temp AS t2m,
               (year || '-' || substr('0' || month, -2) || '-01') AS date
        FROM pasture_soil_moisture
        WHERE {" AND ".join(where)}
        ORDER BY year ASC, month ASC
    """
    rows = _query_db(sql, tuple(params))
    return ApiResponse(success=True, data=rows)
