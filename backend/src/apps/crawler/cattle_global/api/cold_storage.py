"""NASS Cold Storage 冻肉库存 API —— FastAPI 路由。

提供 USDA NASS Cold Storage 冻肉库存月度数据查询接口。
端点由父 router include_router 时添加 prefix。
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Query

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.apps.crawler.cattle_global.application.handlers.cold_storage_handler import (
    ColdStorageHandler,
    ColdStorageQuery,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["冻肉库存"])

_cold_storage_handler = ColdStorageHandler()


@router.get("/")
async def get_cold_storage(
    start: str | None = Query(None, description="起始年份（YYYY）"),
    end: str | None = Query(None, description="结束年份（YYYY）"),
    commodity: str | None = Query(None, description="商品类型过滤，如 'BEEF'、'PORK'"),
) -> ApiResponse[dict[str, Any]]:
    """查询 USDA NASS Cold Storage 冻肉库存月度数据。

    返回按商品类型分组的月度库存量序列。

    数据来源：nass_cold_storage 表（cattle_usa.db）。
    """
    result = _cold_storage_handler.handle(
        ColdStorageQuery(start=start, end=end, commodity=commodity)
    )
    return ApiResponse(success=result["success"], data=result)
