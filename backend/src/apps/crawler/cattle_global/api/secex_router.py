"""SECEX 贸易数据 API —— FastAPI 路由。

提供巴西 SECEX 月度贸易数据聚合查询接口。
从 data/cattle_global/cattle_brazil.db 的 secex_trade 表读取数据。

端点:
  GET /api/v1/cattle-global/secex/trade-summary       — 按 period, hs6, flow 聚合的贸易汇总
  GET /api/v1/cattle-global/secex/trade-detail         — 贸易明细分页查询
  GET /api/v1/cattle-global/secex/trade-by-transport   — 按运输方式×流向×月度聚合
  GET /api/v1/cattle-global/secex/trade-by-customs     — 按海关口岸×月度聚合（Top 10 + Other）
  GET /api/v1/cattle-global/secex/trade-freight-trend  — 运费 & 保险费月度趋势
"""

from __future__ import annotations

import logging
import os
import sqlite3
from typing import Any

from fastapi import APIRouter, Query

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.shared.core.paths import PROJECT_ROOT

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/secex", tags=["SECEX 贸易数据"])

# DB 路径：相对于项目根目录
_PROJECT_ROOT = PROJECT_ROOT  # api/secex_router.py → 项目根
_DB_PATH = str(_PROJECT_ROOT / "data" / "cattle_global" / "cattle_brazil.db")


def _get_db_path() -> str:
    """获取 SECEX 数据库路径，优先使用环境变量。"""
    env_path = os.environ.get("CATTLE_BRAZIL_DB_PATH")
    if env_path and os.path.isfile(env_path):
        return env_path
    if os.path.isfile(_DB_PATH):
        return _DB_PATH
    raise FileNotFoundError(f"SECEX 数据库未找到: {_DB_PATH}")


@router.get("/trade-summary")
async def secex_trade_summary(
    country: str = Query("brazil", description="国家标识（目前仅支持 brazil）"),
    date_start: str | None = Query(None, description="起始月份（YYYY-MM）"),
    date_end: str | None = Query(None, description="结束月份（YYYY-MM）"),
) -> ApiResponse[dict[str, Any]]:
    """查询 SECEX 月度贸易汇总数据。

    按 period, hs6, flow_es 三维聚合 SUM(value_usd)，
    返回适合前端图表渲染的扁平数组。

    Args:
        country: 国家标识（目前仅支持 brazil）
        date_start: 起始月份（YYYY-MM），可选
        date_end: 结束月份（YYYY-MM），可选

    Returns:
        { success: true, data: { data: [{ period, hs6, flow, total_usd }, ...] } }
    """
    if country != "brazil":
        return ApiResponse(
            success=False,
            data={"data": []},
            error=f"不支持的国家: {country}，目前仅支持 brazil",
        )

    try:
        db_path = _get_db_path()
    except FileNotFoundError as e:
        return ApiResponse(success=False, data={"data": []}, error=str(e))

    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        sql = """
            SELECT period, hs6, flow_es AS flow, SUM(value_usd) AS total_usd
            FROM secex_trade
            WHERE 1=1
        """
        params: list[str] = []

        if date_start:
            sql += " AND period >= ?"
            params.append(date_start)
        if date_end:
            sql += " AND period <= ?"
            params.append(date_end)

        sql += " GROUP BY period, hs6, flow_es ORDER BY period, hs6"

        cur.execute(sql, params)
        rows: list[dict[str, Any]] = [dict(r) for r in cur.fetchall()]
        conn.close()

        return ApiResponse(success=True, data={"data": rows})

    except Exception as exc:
        logger.exception("SECEX trade-summary 查询失败")
        return ApiResponse(success=False, data={"data": []}, error=str(exc))


@router.get("/trade-detail")
async def secex_trade_detail(
    country: str = Query("brazil", description="国家标识（目前仅支持 brazil）"),
    date_start: str | None = Query(None, description="起始月份（YYYY-MM）"),
    date_end: str | None = Query(None, description="结束月份（YYYY-MM）"),
    hs6: str | None = Query(None, description="HS6 编码筛选"),
    flow: str | None = Query(None, description="流向筛选: Export | Import"),
    limit: int = Query(10000, description="返回行数上限", ge=1, le=100000),
    offset: int = Query(0, description="偏移量", ge=0),
) -> ApiResponse[dict[str, Any]]:
    """查询 SECEX 贸易明细数据（含 NCM 8 位、州、运输方式、重量、运费等）。

    与 /trade-summary 不同，本端点返回原始明细字段（非聚合），
    适用于下钻分析和明细表展示。

    Args:
        country: 国家标识
        date_start: 起始月份
        date_end: 结束月份
        hs6: HS6 编码筛选
        flow: 流向筛选
        limit: 行数上限
        offset: 偏移量

    Returns:
        { success: true, data: { data: [...], total: N } }
    """
    if country != "brazil":
        return ApiResponse(
            success=False,
            data={"data": [], "total": 0},
            error=f"不支持的国家: {country}",
        )

    try:
        db_path = _get_db_path()
    except FileNotFoundError as e:
        return ApiResponse(success=False, data={"data": [], "total": 0}, error=str(e))

    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        where_clauses: list[str] = []
        params: list[Any] = []

        if date_start:
            where_clauses.append("period >= ?")
            params.append(date_start)
        if date_end:
            where_clauses.append("period <= ?")
            params.append(date_end)
        if hs6:
            where_clauses.append("hs6 = ?")
            params.append(hs6)
        if flow:
            where_clauses.append("flow_es = ?")
            params.append(flow)

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        # 查总数
        cur.execute(f"SELECT COUNT(*) as cnt FROM secex_trade WHERE {where_sql}", params)
        total = cur.fetchone()["cnt"]

        # 查明细
        sql = f"""
            SELECT period, hs6, ncm, flow_es AS flow, flow_zh,
                   state_es, transport_es, customs_office_es,
                   value_usd, weight_kg, qty_stat,
                   freight_usd, insurance_usd
            FROM secex_trade
            WHERE {where_sql}
            ORDER BY period DESC, hs6, ncm
            LIMIT ? OFFSET ?
        """
        cur.execute(sql, params + [limit, offset])
        rows: list[dict[str, Any]] = [dict(r) for r in cur.fetchall()]
        conn.close()

        return ApiResponse(success=True, data={"data": rows, "total": total})

    except Exception as exc:
        logger.exception("SECEX trade-detail 查询失败")
        return ApiResponse(success=False, data={"data": [], "total": 0}, error=str(exc))


@router.get("/trade-by-transport")
async def secex_trade_by_transport(
    country: str = Query("brazil", description="国家标识（目前仅支持 brazil）"),
    date_start: str | None = Query(None, description="起始月份（YYYY-MM）"),
    date_end: str | None = Query(None, description="结束月份（YYYY-MM）"),
) -> ApiResponse[dict[str, Any]]:
    """按运输方式×流向×月度聚合贸易额（用于堆积折线图）。

    按 period, transport_es, flow_es 三维 GROUP BY，SUM(value_usd)。
    flow_es 值映射为中文（export→出口, import→进口）。

    Returns:
        { success: true, data: { data: [{ period, transport, flow, total_usd }, ...] } }
    """
    if country != "brazil":
        return ApiResponse(
            success=False,
            data={"data": []},
            error=f"不支持的国家: {country}，目前仅支持 brazil",
        )

    try:
        db_path = _get_db_path()
    except FileNotFoundError as e:
        return ApiResponse(success=False, data={"data": []}, error=str(e))

    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        sql = """
            SELECT period,
                   transport_es AS transport,
                   CASE flow_es
                       WHEN 'export' THEN '出口'
                       WHEN 'import' THEN '进口'
                       ELSE flow_es
                   END AS flow,
                   SUM(value_usd) AS total_usd
            FROM secex_trade
            WHERE 1=1
        """
        params: list[str] = []

        if date_start:
            sql += " AND period >= ?"
            params.append(date_start)
        if date_end:
            sql += " AND period <= ?"
            params.append(date_end)

        sql += " GROUP BY period, transport_es, flow_es ORDER BY period, transport_es"

        cur.execute(sql, params)
        rows: list[dict[str, Any]] = [dict(r) for r in cur.fetchall()]
        conn.close()

        return ApiResponse(success=True, data={"data": rows})

    except Exception as exc:
        logger.exception("SECEX trade-by-transport 查询失败")
        return ApiResponse(success=False, data={"data": []}, error=str(exc))


@router.get("/trade-by-customs")
async def secex_trade_by_customs(
    country: str = Query("brazil", description="国家标识（目前仅支持 brazil）"),
    date_start: str | None = Query(None, description="起始月份（YYYY-MM）"),
    date_end: str | None = Query(None, description="结束月份（YYYY-MM）"),
) -> ApiResponse[dict[str, Any]]:
    """按海关口岸×月度聚合贸易额（Top 10 + Other，用于堆积折线图）。

    先查全时段 Top 10 口岸（SUM(value_usd) GROUP BY customs_office_es ORDER BY SUM DESC LIMIT 10），
    再按 period, customs_office_es GROUP BY，非 Top 10 的归为 "Other"。

    Returns:
        { success: true, data: { data: [{ period, customs_office, total_usd }, ...] } }
    """
    if country != "brazil":
        return ApiResponse(
            success=False,
            data={"data": []},
            error=f"不支持的国家: {country}，目前仅支持 brazil",
        )

    try:
        db_path = _get_db_path()
    except FileNotFoundError as e:
        return ApiResponse(success=False, data={"data": []}, error=str(e))

    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        # Step 1: 查 Top 10 口岸（全时段）
        top_sql = """
            SELECT customs_office_es, SUM(value_usd) AS total
            FROM secex_trade
            GROUP BY customs_office_es
            ORDER BY total DESC
            LIMIT 10
        """
        cur.execute(top_sql)
        top_offices = set(r["customs_office_es"] for r in cur.fetchall())

        # Step 2: 按 period, customs_office_es 聚合
        sql = """
            SELECT period,
                   customs_office_es,
                   SUM(value_usd) AS total_usd
            FROM secex_trade
            WHERE 1=1
        """
        params: list[str] = []

        if date_start:
            sql += " AND period >= ?"
            params.append(date_start)
        if date_end:
            sql += " AND period <= ?"
            params.append(date_end)

        sql += " GROUP BY period, customs_office_es ORDER BY period, customs_office_es"

        cur.execute(sql, params)
        raw_rows: list[dict[str, Any]] = [dict(r) for r in cur.fetchall()]
        conn.close()

        # Step 3: 非 Top 10 归为 "Other"，重新聚合
        other_map: dict[str, float] = {}
        result_rows: list[dict[str, Any]] = []
        for row in raw_rows:
            office = row["customs_office_es"]
            period = row["period"]
            usd = row["total_usd"] or 0.0
            if office in top_offices:
                result_rows.append(
                    {
                        "period": period,
                        "customs_office": office,
                        "total_usd": usd,
                    }
                )
            else:
                other_map[period] = other_map.get(period, 0.0) + usd

        for period, usd in other_map.items():
            result_rows.append(
                {
                    "period": period,
                    "customs_office": "Other",
                    "total_usd": usd,
                }
            )

        # 排序
        result_rows.sort(key=lambda r: (r["period"], r["customs_office"]))

        return ApiResponse(success=True, data={"data": result_rows})

    except Exception as exc:
        logger.exception("SECEX trade-by-customs 查询失败")
        return ApiResponse(success=False, data={"data": []}, error=str(exc))


@router.get("/trade-freight-trend")
async def secex_trade_freight_trend(
    country: str = Query("brazil", description="国家标识（目前仅支持 brazil）"),
    date_start: str | None = Query(None, description="起始月份（YYYY-MM）"),
    date_end: str | None = Query(None, description="结束月份（YYYY-MM）"),
) -> ApiResponse[dict[str, Any]]:
    """按月聚合运费 & 保险费趋势（用于堆积折线图）。

    按 period GROUP BY，SUM(freight_usd), SUM(insurance_usd)。

    Returns:
        { success: true, data: { data: [{ period, total_freight_usd, total_insurance_usd }, ...] } }
    """
    if country != "brazil":
        return ApiResponse(
            success=False,
            data={"data": []},
            error=f"不支持的国家: {country}，目前仅支持 brazil",
        )

    try:
        db_path = _get_db_path()
    except FileNotFoundError as e:
        return ApiResponse(success=False, data={"data": []}, error=str(e))

    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        sql = """
            SELECT period,
                   SUM(freight_usd) AS total_freight_usd,
                   SUM(insurance_usd) AS total_insurance_usd
            FROM secex_trade
            WHERE 1=1
        """
        params: list[str] = []

        if date_start:
            sql += " AND period >= ?"
            params.append(date_start)
        if date_end:
            sql += " AND period <= ?"
            params.append(date_end)

        sql += " GROUP BY period ORDER BY period"

        cur.execute(sql, params)
        rows: list[dict[str, Any]] = [dict(r) for r in cur.fetchall()]
        conn.close()

        return ApiResponse(success=True, data={"data": rows})

    except Exception as exc:
        logger.exception("SECEX trade-freight-trend 查询失败")
        return ApiResponse(success=False, data={"data": []}, error=str(exc))
