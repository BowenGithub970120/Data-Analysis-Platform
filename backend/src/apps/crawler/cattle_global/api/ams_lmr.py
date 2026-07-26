"""AMS LMR (Livestock Mandatory Reporting) API —— FastAPI 路由。

暴露 USDA AMS LMR 适配器采集的两张表数据：
  - ams_lmr_cattle_prices: 活牛价格（含 quality_grade、weight_range、avg_dress_pct）
  - ams_lmr_boxed_beef: 箱装牛肉切块价格（含 quality_grade、cut_type）

数据来源：cattle_usa.db，由 usda_ams_lmr.py 适配器采集。
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Query

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["AMS LMR 市场数据"])

# DB 路径
_PROJECT_ROOT = Path(__file__).resolve().parents[6]
_DB_PATH = str(_PROJECT_ROOT / "data" / "cattle_global" / "cattle_usa.db")


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(_DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def _build_where(
    start: str | None,
    end: str | None,
    extra_filters: dict[str, str] | None = None,
) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if start:
        clauses.append("report_date >= ?")
        params.append(start)
    if end:
        clauses.append("report_date <= ?")
        params.append(end)
    if extra_filters:
        for col, val in extra_filters.items():
            clauses.append(f"{col} = ?")
            params.append(val)
    return (" AND ".join(clauses) if clauses else "1=1", params)


# ━━━ 活牛价格 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/cattle-prices")
async def get_cattle_prices(
    start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
    quality_grade: str | None = Query(None, description="质量等级: Choice | Select"),
    trade_type: str | None = Query(None, description="交易类型: Negotiated | Forward_Contract"),
    weight_range: str | None = Query(None, description="重量区间"),
) -> ApiResponse[dict[str, Any]]:
    """查询 AMS LMR 活牛价格数据。

    返回含 quality_grade（质量等级）、weight_range（重量区间）、
    avg_dress_pct（屠宰率）等字段的完整明细。
    """
    extra: dict[str, str] = {}
    if quality_grade:
        extra["quality_grade"] = quality_grade
    if trade_type:
        extra["trade_type"] = trade_type
    if weight_range:
        extra["weight_range"] = weight_range

    where_sql, params = _build_where(start, end, extra)

    try:
        conn = _get_conn()
        try:
            cur = conn.cursor()
            sql = f"""
                SELECT report_date, report_slug, category,
                       quality_grade, weight_range, trade_type, price_type,
                       price_dollars_per_cwt, head_count,
                       avg_weight_lbs, avg_dress_pct
                FROM ams_lmr_cattle_prices
                WHERE {where_sql}
                ORDER BY report_date DESC, category, quality_grade
            """
            cur.execute(sql, params)
            rows: list[dict[str, Any]] = [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

        # 按 quality_grade 分组系列
        series_map: dict[str, list[dict[str, Any]]] = {}
        grades: set[str] = set()
        for r in rows:
            g = r.get("quality_grade") or "Unknown"
            grades.add(g)
            if g not in series_map:
                series_map[g] = []
            series_map[g].append(
                {
                    "date": r["report_date"],
                    "price": r["price_dollars_per_cwt"],
                    "head_count": r["head_count"],
                    "avg_weight_lbs": r["avg_weight_lbs"],
                    "avg_dress_pct": r["avg_dress_pct"],
                    "category": r["category"],
                    "trade_type": r["trade_type"],
                    "weight_range": r["weight_range"],
                }
            )

        return ApiResponse(
            success=True,
            data={
                "items": rows,
                "series": {g: series_map[g] for g in sorted(grades)},
                "quality_grades": sorted(grades),
                "total": len(rows),
            },
        )
    except Exception as exc:
        logger.exception("AMS LMR cattle-prices 查询失败")
        return ApiResponse(success=False, data={}, error=str(exc))


# ━━━ 箱装牛肉切块价格 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/boxed-beef")
async def get_boxed_beef(
    start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
    quality_grade: str | None = Query(None, description="质量等级: Choice | Select"),
    cut_type: str | None = Query(None, description="切割类型"),
) -> ApiResponse[dict[str, Any]]:
    """查询 AMS LMR 箱装牛肉切块价格数据。

    返回含 quality_grade（质量等级）、cut_type（切割类型）、
    load_count（装载量）、change_prev_week/year 的完整明细。
    """
    extra: dict[str, str] = {}
    if quality_grade:
        extra["quality_grade"] = quality_grade
    if cut_type:
        extra["cut_type"] = cut_type

    where_sql, params = _build_where(start, end, extra)

    try:
        conn = _get_conn()
        try:
            cur = conn.cursor()
            sql = f"""
                SELECT report_date, cutout_name, quality_grade, cut_type,
                       price_type, price_dollars_per_cwt, load_count,
                       change_prev_week, change_prev_year
                FROM ams_lmr_boxed_beef
                WHERE {where_sql}
                ORDER BY report_date DESC, cutout_name, quality_grade
            """
            cur.execute(sql, params)
            rows: list[dict[str, Any]] = [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

        # 按 cutout_name 分组系列
        series_map: dict[str, list[dict[str, Any]]] = {}
        cutouts: set[str] = set()
        for r in rows:
            cn = r.get("cutout_name") or "Unknown"
            cutouts.add(cn)
            if cn not in series_map:
                series_map[cn] = []
            series_map[cn].append(
                {
                    "date": r["report_date"],
                    "price": r["price_dollars_per_cwt"],
                    "load_count": r["load_count"],
                    "quality_grade": r["quality_grade"],
                    "cut_type": r["cut_type"],
                    "change_prev_week": r.get("change_prev_week"),
                    "change_prev_year": r.get("change_prev_year"),
                }
            )

        return ApiResponse(
            success=True,
            data={
                "items": rows,
                "series": {cn: series_map[cn] for cn in sorted(cutouts)},
                "cutout_names": sorted(cutouts),
                "total": len(rows),
            },
        )
    except Exception as exc:
        logger.exception("AMS LMR boxed-beef 查询失败")
        return ApiResponse(success=False, data={}, error=str(exc))
