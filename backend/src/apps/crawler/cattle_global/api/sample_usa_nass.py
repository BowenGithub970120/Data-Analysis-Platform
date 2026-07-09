"""🇺🇸 美国 NASS 全美牛数据采样（架构 §4.2 + 7.1）。

源：cattle_usa.db::nass_cattle_data（42.3 万行）
路径：GET /api/v1/cattle-global/usa/nass-cattle-data/sample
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
router = APIRouter(prefix="/usa", tags=["USA 采样"])


@router.get("/nass-cattle-data/sample", response_model=SampleResponse)
async def sample_nass_cattle_data(
    select: list[str] = Query(default_factory=list, description="品类过滤 (e.g. cattle/inventory)"),
    region: str | None = Query(None, description="州代码 (e.g. TX)"),
    category: str | None = Query(None, description="类别 (e.g. beef_cows)"),
    topN: int = Query(default=200, le=SAMPLE_TOP_N_LIMIT),
    db: Session = Depends(get_db),
) -> SampleResponse:
    """NASS 牛数据采样：按 region/category 切片，TopN 默认 200。"""
    repo = SqlDataQueryRepository(session=db)
    try:
        filters: dict[str, Any] = {}
        if region:
            filters["state_alpha"] = region
        if category:
            filters["statisticcat_desc"] = category
        result = await repo.query_table(
            source_name="usa",
            table_name="nass_cattle_data",
            filters=filters or None,
            page=1,
            page_size=topN,
        )
        rows = result.get("rows", [])
        note = f"按 region={region or '*'}, category={category or '*'} 切片 Top{topN}"
        return SampleResponse(data=rows, total=result.get("total", 0), sampleNote=note)
    except Exception as exc:
        logger.exception("sample_nass_cattle_data failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc
