"""🇪🇺 欧盟肉类产量采样（架构 §4.2 + 7.1）。

源：cattle_europe.db::euro_meat_prod（25.7 万行）
路径：GET /api/v1/cattle-global/europe/meat-prod/sample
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
router = APIRouter(prefix="/europe", tags=["Europe 采样"])


@router.get("/meat-prod/sample", response_model=SampleResponse)
async def sample_europe_meat_prod(
    memberState: str | None = Query(None, description="EU27 成员国代码 (e.g. FR)"),
    year: int | None = Query(None, description="年度过滤"),
    topN: int = Query(default=20, le=SAMPLE_TOP_N_LIMIT),
    db: Session = Depends(get_db),
) -> SampleResponse:
    """欧盟肉类产量采样：按成员国/年度切片，默认 Top20。"""
    repo = SqlDataQueryRepository(session=db)
    try:
        filters: dict[str, Any] = {}
        if memberState:
            filters["geo_zh"] = memberState
        if year is not None:
            filters["year"] = year
        result = await repo.query_table(
            source_name="europe",
            table_name="euro_meat_prod",
            filters=filters or None,
            page=1,
            page_size=topN,
        )
        rows = result.get("rows", [])
        note = f"按 memberState={memberState or '*'}, year={year or '*'} 切片 Top{topN}"
        return SampleResponse(data=rows, total=result.get("total", 0), sampleNote=note)
    except Exception as exc:
        logger.exception("sample_europe_meat_prod failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc
