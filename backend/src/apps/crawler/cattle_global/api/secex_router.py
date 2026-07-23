"""SECEX 贸易数据 API —— FastAPI 路由。

提供巴西 SECEX 月度贸易数据聚合查询接口。
从 data/cattle_global/cattle_brazil.db 的 secex_trade 表读取数据。

端点:
  GET /api/v1/cattle-global/secex/trade-summary — 按 period, hs6, flow 聚合的贸易汇总
"""

from __future__ import annotations

import logging
import os
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Query

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/secex", tags=["SECEX 贸易数据"])

# DB 路径：相对于项目根目录
_PROJECT_ROOT = Path(__file__).resolve().parents[6]  # api/secex_router.py → 项目根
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
