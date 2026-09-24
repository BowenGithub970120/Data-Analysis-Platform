"""AMS LMR (Livestock Mandatory Reporting) API —— FastAPI 路由。

暴露 USDA AMS LMR 适配器采集的两张表数据：
  - ams_lmr_cattle_prices: 活牛价格（含 quality_grade、weight_range、avg_dress_pct）
  - ams_lmr_boxed_beef: 箱装牛肉切块价格（含 quality_grade、cut_type）

数据来源：cattle_usa.db，由 usda_ams_lmr.py 适配器采集。
"""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

from fastapi import APIRouter, Query

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.shared.core.paths import PROJECT_ROOT

logger = logging.getLogger(__name__)

router = APIRouter(tags=["AMS LMR 市场数据"])

# DB 路径
_PROJECT_ROOT = PROJECT_ROOT
_DB_PATH = str(_PROJECT_ROOT / "data" / "cattle_global" / "cattle_usa.db")

# #9 修复：_build_where 直接把列名 f-string 插值进 SQL，需白名单防止注入/误用。
# #8/#10 维表化：新增 section_slug 规范键过滤（稳定键，避免 section_name 大小写/自由文本歧义）。
_ALLOWED_FILTER_COLS = {"quality_grade", "trade_type", "weight_range", "cut_type", "section_name", "section_slug"}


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
            if col not in _ALLOWED_FILTER_COLS:
                logger.debug("LMR: ignored non-allowlisted filter column: %s", col)
                continue
            clauses.append(f"{col} = ?")
            params.append(val)
    return (" AND ".join(clauses) if clauses else "1=1", params)


def _paginate(
    rows: list[dict[str, Any]],
    page: int,
    page_size: int,
) -> tuple[list[dict[str, Any]], int]:
    """对内存结果集做分页（#1 修复：避免一次性把全量行传回前端）。

    page_size=0 表示返回全部（向后兼容旧调用方）。返回 (本页行, 真实总数)。
    """
    total = len(rows)
    if page_size and page_size > 0:
        start = (max(page, 1) - 1) * page_size
        return rows[start : start + page_size], total
    return rows, total


# ━━━ 活牛价格 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/cattle-prices")
async def get_cattle_prices(
    start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
    quality_grade: str | None = Query(None, description="质量等级: Choice | Select"),
    trade_type: str | None = Query(None, description="交易类型: Negotiated | Forward_Contract"),
    weight_range: str | None = Query(None, description="重量区间"),
    page: int = Query(1, ge=1, description="页码（从 1 开始）"),
    page_size: int = Query(0, ge=0, le=2000, description="每页行数；0=返回全部（向后兼容）"),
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

        items, total = _paginate(rows, page, page_size)
        return ApiResponse(
            success=True,
            data={
                "items": items,
                "series": {g: series_map[g] for g in sorted(grades)},
                "quality_grades": sorted(grades),
                "total": total,
                "page": page,
                "page_size": page_size,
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
    page: int = Query(1, ge=1, description="页码（从 1 开始）"),
    page_size: int = Query(0, ge=0, le=2000, description="每页行数；0=返回全部（向后兼容）"),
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

        # 归一化为前端契约字段（AmsLmrBoxedBeefRow）
        # 后端 DB 列名 report_date/price_dollars_per_cwt → 前端 date/avg_price_cwt
        out_rows: list[dict[str, Any]] = []
        for r in rows:
            out_rows.append(
                {
                    "date": r["report_date"],
                    "cutout_name": r.get("cutout_name") or "",
                    "quality_grade": r["quality_grade"],
                    "cut_type": r["cut_type"],
                    "price_type": r["price_type"],
                    "avg_price_cwt": r["price_dollars_per_cwt"],
                    "load_count": r["load_count"],
                    "change_prev_week": r.get("change_prev_week"),
                    "change_prev_year": r.get("change_prev_year"),
                    "region": "",
                }
            )

        # 按 cutout_name 分组系列
        series_map: dict[str, list[dict[str, Any]]] = {}
        cutouts: set[str] = set()
        for r in out_rows:
            cn = r["cutout_name"] or "Unknown"
            cutouts.add(cn)
            series_map.setdefault(cn, []).append(
                {
                    "date": r["date"],
                    "price": r["avg_price_cwt"],
                    "avg_price_cwt": r["avg_price_cwt"],
                    "load_count": r["load_count"],
                    "quality_grade": r["quality_grade"],
                    "cut_type": r["cut_type"],
                    "change_prev_week": r.get("change_prev_week"),
                    "change_prev_year": r.get("change_prev_year"),
                }
            )

        items, total = _paginate(out_rows, page, page_size)
        return ApiResponse(
            success=True,
            data={
                "items": items,
                "series": {cn: series_map[cn] for cn in sorted(cutouts)},
                "cutout_names": sorted(cutouts),
                "total": total,
                "page": page,
                "page_size": page_size,
            },
        )
    except Exception as exc:
        logger.exception("AMS LMR boxed-beef 查询失败")
        return ApiResponse(success=False, data={}, error=str(exc))


# ━━━ 箱装牛肉明细切块 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/boxed-beef-cuts")
async def get_boxed_beef_cuts(
    start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
    section_name: str | None = Query(
        None,
        description="明细段: Choice Cuts | Select Cuts | Choice and Select Cuts | Ground Beef | Blended Ground Beef | Beef Trimmings",
    ),
    section_slug: str | None = Query(
        None,
        description="明细段规范键（维表化后的稳定过滤，如 choice_cuts | select_cuts | ground_beef | beef_trimmings）",
    ),
    quality_grade: str | None = Query(None, description="质量等级: Choice | Select | Choice/Select"),
    page: int = Query(1, ge=1, description="页码（从 1 开始）"),
    page_size: int = Query(0, ge=0, le=2000, description="每页行数；0=返回全部（向后兼容）"),
) -> ApiResponse[dict[str, Any]]:
    """查询 AMS LMR 箱装牛肉明细切块数据（Choice/Select Cuts、Ground Beef、Trimmings 等）。

    返回含 section_name（明细段）、cut_description（具体切块）、quality_grade、
    price_dollars_per_cwt（weighted_average）、price_range_low/high、
    number_trades、total_pounds 的完整明细。
    """
    extra: dict[str, str] = {}
    if section_name:
        extra["section_name"] = section_name
    if section_slug:
        extra["section_slug"] = section_slug
    if quality_grade:
        extra["quality_grade"] = quality_grade

    where_sql, params = _build_where(start, end, extra)

    try:
        conn = _get_conn()
        try:
            cur = conn.cursor()
            sql = f"""
                SELECT report_date, section_name, section_slug, cut_description, quality_grade,
                       price_dollars_per_cwt, price_range_low, price_range_high,
                       number_trades, total_pounds
                FROM ams_lmr_boxed_beef_cuts
                WHERE {where_sql}
                ORDER BY report_date DESC, section_name, cut_description
            """
            cur.execute(sql, params)
            rows: list[dict[str, Any]] = [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

        # 归一化为前端契约字段
        out_rows: list[dict[str, Any]] = []
        for r in rows:
            out_rows.append(
                {
                    "date": r["report_date"],
                    "section_name": r["section_name"],
                    "section_slug": r["section_slug"],
                    "cut_description": r["cut_description"],
                    "quality_grade": r["quality_grade"],
                    "avg_price_cwt": r["price_dollars_per_cwt"],
                    "price_range_low": r["price_range_low"],
                    "price_range_high": r["price_range_high"],
                    "number_trades": r["number_trades"],
                    "total_pounds": r["total_pounds"],
                }
            )

        # #1 修复：分页返回，避免一次性把全量明细（可达万行）传回前端；
        # #12 修复：移除未使用的 sections/section_names 分组（前端自行分组），仅保留真实 total。
        items, total = _paginate(out_rows, page, page_size)
        return ApiResponse(
            success=True,
            data={
                "items": items,
                "total": total,
                "page": page,
                "page_size": page_size,
            },
        )
    except Exception as exc:
        logger.exception("AMS LMR boxed-beef-cuts 查询失败")
        return ApiResponse(success=False, data={}, error=str(exc))
