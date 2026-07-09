"""🇺🇾 乌拉圭周度出肉率采样（架构 §4.2 + 7.1）。

源：cattle_uruguay.db::inac_weekly_dressing_dcp3_bdd（3 万行）
路径：GET /api/v1/cattle-global/uruguay/weekly-dressing/sample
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
router = APIRouter(prefix="/uruguay", tags=["Uruguay 采样"])


@router.get("/weekly-dressing/sample", response_model=SampleResponse)
async def sample_uruguay_weekly_dressing(
    week: str | None = Query(None, description="ISO 周 (e.g. 2025-W30)"),
    topN: int = Query(default=104, le=SAMPLE_TOP_N_LIMIT, description="默认 104 周 ≈ 近 2 年"),
    db: Session = Depends(get_db),
) -> SampleResponse:
    """乌拉圭周度出肉率采样：按周切片，默认 Top104。"""
    repo = SqlDataQueryRepository(session=db)
    try:
        filters: dict[str, Any] = {}
        if week:
            filters["week_number"] = week
        result = await repo.query_table(
            source_name="uruguay",
            table_name="inac_weekly_dressing_dcp3_bdd",
            filters=filters or None,
            page=1,
            page_size=topN,
        )
        rows = result.get("rows", [])
        note = f"按 week={week or '*'} 切片 Top{topN}（近 2 年）"
        return SampleResponse(data=rows, total=result.get("total", 0), sampleNote=note)
    except Exception as exc:
        logger.exception("sample_uruguay_weekly_dressing failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc
