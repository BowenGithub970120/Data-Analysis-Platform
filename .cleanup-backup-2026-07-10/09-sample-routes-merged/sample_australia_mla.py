"""🇦🇺 澳大利亚 MLA 交易市场采样（架构 §4.2 + 7.1）。

源：cattle_mla.db::mla_report6_indicators_by_saleyard（826 万行）
路径：GET /api/v1/cattle-global/australia/mla-saleyard/sample
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.db.engine import get_db
from backend.src.apps.crawler.cattle_global.api.pagination_config import (
    SAMPLE_TOP_N_LIMIT,
)
from backend.src.apps.crawler.cattle_global.api.schemas import SampleResponse
from backend.src.apps.crawler.cattle_global.infrastructure.repositories import (
    SqlDataQueryRepository,
)

logger = logging.getLogger(__name__)

# 注意：父 router 已有 /api/v1/cattle-global 前缀，本 router 不再重复
router = APIRouter(prefix="/australia", tags=["Australia 采样"])


@router.get("/mla-saleyard/sample", response_model=SampleResponse)
async def sample_australia_mla_saleyard(
    saleyard: str | None = Query(None, description="交易市场名 (e.g. MLA_NLRS_Wagga)"),
    indicator: str | None = Query(None, description="指标 (e.g. cattle_price)"),
    topN: int = Query(default=100, le=SAMPLE_TOP_N_LIMIT),
    db: Session = Depends(get_db),
) -> SampleResponse:
    """MLA 交易市场指标采样：按 saleyard/indicator 切片，默认 Top100。"""
    repo = SqlDataQueryRepository(session=db)
    try:
        filters: dict[str, Any] = {}
        if saleyard:
            filters["saleyard_id"] = saleyard
        if indicator:
            filters["indicator_id"] = indicator
        result = await repo.query_table(
            source_name="mla",
            table_name="mla_report6_indicators_by_saleyard",
            filters=filters or None,
            page=1,
            page_size=topN,
        )
        rows = result.get("rows", [])
        note = f"按 saleyard={saleyard or '*'}, indicator={indicator or '*'} 切片 Top{topN}"
        return SampleResponse(data=rows, total=result.get("total", 0), sampleNote=note)
    except Exception as exc:
        logger.exception("sample_australia_mla_saleyard failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc
