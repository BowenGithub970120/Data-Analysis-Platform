"""USDA ERS Feed Grains API —— FastAPI 路由。

提供 USDA ERS Feed Grains Yearbook 饲料谷物数据查询接口。
端点由父 router include_router 时添加 prefix。
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Query

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.apps.crawler.cattle_global.application.handlers.ers_feed_grains_handler import (
    ERSFeedGrainsHandler,
    ERSFeedGrainsQuery,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["饲料谷物"])

_ers_feed_grains_handler = ERSFeedGrainsHandler()


@router.get("/")
async def get_ers_feed_grains(
    commodity: str | None = Query(None, description="商品过滤，如 'Corn'、'Soybeans'、'Wheat'"),
    metric: str | None = Query(None, description="指标过滤，如 'Production'、'Feed and residual use'"),
    start_year: int | None = Query(None, description="起始年份"),
    end_year: int | None = Query(None, description="结束年份"),
) -> ApiResponse[dict[str, Any]]:
    """查询 USDA ERS Feed Grains Yearbook 饲料谷物数据。

    返回玉米、大豆、小麦等饲料谷物的 Feed Use, Production, Stocks 数据。

    数据来源：ers_feed_grains 表（cattle_usa.db）。
    """
    result = _ers_feed_grains_handler.handle(
        ERSFeedGrainsQuery(
            commodity=commodity,
            metric=metric,
            start_year=start_year,
            end_year=end_year,
        )
    )
    return ApiResponse(success=result["success"], data=result)
