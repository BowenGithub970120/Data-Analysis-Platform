"""Cattle Global 4 国采样路由（架构 §4.2 + 7.1）。

原拆分文件 sample_usa_nass.py / sample_australia_mla.py / sample_europe_meat.py /
sample_uruguay_dressing.py 已合并于此（2026-07-10 清理），4 个子 router 行为完全保留。

端点（父 router 前缀 /api/v1/cattle-global）：
  GET /usa/nass-cattle-data/sample        → NASS 牛数据采样
  GET /australia/mla-saleyard/sample      → MLA 交易市场采样
  GET /europe/meat-prod/sample            → EU 肉类产量采样
  GET /uruguay/weekly-dressing/sample     → 乌拉圭周度出肉率采样
"""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.src.apps.crawler.cattle_global.api.pagination_config import (
    SAMPLE_TOP_N_LIMIT,
)
from backend.src.apps.crawler.cattle_global.api.schemas import SampleResponse
from backend.src.apps.crawler.cattle_global.application.handlers.sample_data_handler import (
    SampleDataHandler,
    SampleDataQuery,
)
from backend.src.apps.crawler.cattle_global.infrastructure.repositories import (
    SqlDataQueryRepository,
)
from backend.src.db.engine import get_db

logger = logging.getLogger(__name__)


async def _query_sample(
    db: Session,
    source_name: str,
    table_name: str,
    filters: dict[str, Any] | None,
    topN: int,
    note: str,
) -> SampleResponse:
    """统一采样查询：按 filters 切片，单表 TopN。"""
    handler = SampleDataHandler(session=db)
    try:
        result = await handler.handle(
            SampleDataQuery(
                source_name=source_name,
                table_name=table_name,
                filters=filters or None,
                top_n=topN,
                note=note,
            )
        )
        if result.get("error"):
            raise HTTPException(status_code=500, detail=result["error"])
        return SampleResponse(
            data=result.get("data", []),
            total=result.get("total", 0),
            sampleNote=result.get("sampleNote", note),
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("sample query failed: %s/%s", source_name, table_name)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ── 🇺🇸 USA NASS ──────────────────────────────────────────────────────────

usa_router = APIRouter(prefix="/usa", tags=["USA 采样"])


@usa_router.get("/nass-cattle-data/sample", response_model=SampleResponse)
async def sample_nass_cattle_data(
    region: str | None = Query(None, description="州代码 (e.g. TX)"),
    category: str | None = Query(None, description="统计类别 (e.g. INVENTORY)"),
    agg_level: str | None = Query(None, description="聚合层级 (e.g. NATIONAL, STATE)"),
    commodity: str | None = Query(None, description="品种 (e.g. CATTLE)"),
    topN: int = Query(default=1000, le=SAMPLE_TOP_N_LIMIT),
    db: Session = Depends(get_db),
) -> SampleResponse:
    """NASS 牛数据采样：按 region/category/agg_level/commodity 切片，TopN 默认 1000。"""
    filters: dict[str, Any] = {}
    if region:
        filters["state_alpha"] = region
    if category:
        filters["statisticcat_desc"] = category
    if agg_level:
        filters["agg_level_desc"] = agg_level
    if commodity:
        filters["commodity_desc"] = commodity
    note = f"按 region={region or '*'}, category={category or '*'}, agg_level={agg_level or '*'}, commodity={commodity or '*'} 切片 Top{topN}"
    return await _query_sample(
        db,
        source_name="usa",
        table_name="nass_cattle_data",
        filters=filters,
        topN=topN,
        note=note,
    )


# ── 🇦🇺 Australia MLA ────────────────────────────────────────────────────

australia_router = APIRouter(prefix="/australia", tags=["Australia 采样"])


@australia_router.get("/mla-saleyard/sample", response_model=SampleResponse)
async def sample_australia_mla_saleyard(
    saleyard: str | None = Query(None, description="交易市场名 (e.g. MLA_NLRS_Wagga)"),
    indicator: str | None = Query(None, description="指标 (e.g. cattle_price)"),
    topN: int = Query(default=500, le=SAMPLE_TOP_N_LIMIT),
    db: Session = Depends(get_db),
) -> SampleResponse:
    """MLA 交易市场指标采样：按 saleyard/indicator 切片，默认 Top500。"""
    filters: dict[str, Any] = {}
    if saleyard:
        filters["saleyard_id"] = saleyard
    if indicator:
        filters["indicator_id"] = indicator
    note = f"按 saleyard={saleyard or '*'}, indicator={indicator or '*'} 切片 Top{topN}"
    return await _query_sample(
        db,
        source_name="mla",
        table_name="mla_report6_indicators_by_saleyard",
        filters=filters,
        topN=topN,
        note=note,
    )


# ── 🇪🇺 Europe Meat Production ───────────────────────────────────────────

europe_router = APIRouter(prefix="/europe", tags=["Europe 采样"])


@europe_router.get("/meat-prod/sample", response_model=SampleResponse)
async def sample_europe_meat_prod(
    memberState: str | None = Query(None, description="EU27 成员国代码 (e.g. FR)"),
    year: int | None = Query(None, description="年度过滤"),
    topN: int = Query(default=500, le=SAMPLE_TOP_N_LIMIT),
    db: Session = Depends(get_db),
) -> SampleResponse:
    """欧盟肉类产量采样：按成员国/年度切片，默认 Top500。"""
    filters: dict[str, Any] = {}
    if memberState:
        filters["geo_zh"] = memberState
    if year is not None:
        filters["year"] = year
    note = f"按 memberState={memberState or '*'}, year={year or '*'} 切片 Top{topN}"
    return await _query_sample(
        db,
        source_name="europe",
        table_name="euro_meat_prod",
        filters=filters,
        topN=topN,
        note=note,
    )


@europe_router.get("/beef-prod/yearly", response_model=SampleResponse)
async def europe_beef_production_yearly() -> SampleResponse:
    """欧盟牛肉总计按年聚合（EU27 汇总，用于上游产量趋势图）。

    原 euro_meat_prod 为 515k 行大表，前端采样仅取 2000 行（按 rowid），
    导致牛肉总计行被截断、近年产量在图表中归零。此处直接在 DB 层按年 SUM
    聚合，返回约 63 行（1964-2026），彻底规避采样截断。
    """
    repo = SqlDataQueryRepository()
    db_path = repo.get_db_path("europe")
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT CAST(year AS INTEGER) AS year, SUM(value) AS value
            FROM euro_meat_prod
            WHERE meat_zh = ? AND year IS NOT NULL
            GROUP BY year
            ORDER BY year
            """,
            ("牛肉总计",),
        ).fetchall()
    finally:
        conn.close()
    data = [{"year": r["year"], "value": r["value"], "meat_zh": "牛肉总计", "unit": "T"} for r in rows]
    return SampleResponse(
        data=data,
        total=len(data),
        sampleNote="EU27 牛肉总计按年聚合（1964-2026）",
    )


# ── 🇺🇾 Uruguay Weekly Dressing ──────────────────────────────────────────

uruguay_router = APIRouter(prefix="/uruguay", tags=["Uruguay 采样"])


@uruguay_router.get("/weekly-dressing/sample", response_model=SampleResponse)
async def sample_uruguay_weekly_dressing(
    week: str | None = Query(None, description="ISO 周 (e.g. 2025-W30)"),
    topN: int = Query(default=104, le=SAMPLE_TOP_N_LIMIT, description="默认 104 周 ≈ 近 2 年"),
    db: Session = Depends(get_db),
) -> SampleResponse:
    """乌拉圭周度出肉率采样：按周切片，默认 Top104。"""
    filters: dict[str, Any] = {}
    if week:
        filters["week_number"] = week
    note = f"按 week={week or '*'} 切片 Top{topN}（近 2 年）"
    return await _query_sample(
        db,
        source_name="uruguay",
        table_name="inac_weekly_dressing_dcp3_bdd",
        filters=filters,
        topN=topN,
        note=note,
    )
