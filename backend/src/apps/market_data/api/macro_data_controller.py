"""宏观数据上下文 - DDD API 控制器

命名约定：
  - macro_data_router: 宏观数据（/api/v1/market-data/macro/*）
"""

from __future__ import annotations

# ── router 注册元信息（声明式配置，被 router_registry 消费）──
__router_meta__ = {
    "macro_data_router": {"domain": "MarketData"},
}

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.src.apps.market_data.infrastructure.market.market_price_service import (
    batch_delete_macro,
    delete_all_macro,
    delete_macro,
    query_macro_data,
)
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.safe_api import safe_api_call

logger = logging.getLogger(__name__)

from backend.src.apps import ROUTER_PREFIX

macro_data_router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/market-data/macro", tags=["宏观数据"], dependencies=[Depends(get_current_user)]
)


class BatchDeleteRequest(BaseModel):
    ids: list[int] = Field(..., min_length=1)


@macro_data_router.post("/sync")
def sync_macro_data(
    keyword: str = Query(""),
    limit: int = Query(0, ge=0, le=500),
    pageSize: int = Query(500, ge=1, le=500),
    category: str = Query("", description="逗号分隔的 category 值，如 1,2,3,4,5,6,7,8"),
):
    from backend.src.apps.business_crawler.mooket_macro_data import MooketMacroAuthError, MooketMacroSyncService

    cat_list: list[int] | None = None
    if category.strip():
        try:
            cat_list = [int(c.strip()) for c in category.split(",") if c.strip()]
        except ValueError:
            raise HTTPException(status_code=400, detail="category 格式错误，需为逗号分隔的整数")
    try:
        service = MooketMacroSyncService()
        return safe_api_call(
            lambda: service.sync_macro_data(keyword=keyword, limit=limit, page_size=pageSize, category=cat_list),
            error_msg="同步宏观数据失败",
        )
    except MooketMacroAuthError:
        raise HTTPException(status_code=401, detail="认证失败")  # noqa: B904


@macro_data_router.delete("")
def delete_all_macro_data(confirm: str = Query(...)):
    if confirm != "YES":
        raise HTTPException(status_code=400, detail="Missing confirm=YES")
    delete_all_macro(confirm)
    return {"message": "All macro data cleared"}


@macro_data_router.delete("/{macro_id}")
def delete_macro_data(macro_id: int):
    delete_macro(macro_id)
    return {"message": "Deleted"}


@macro_data_router.post("/batch-delete")
def batch_delete_macro_data(data: BatchDeleteRequest):
    batch_delete_macro(data.ids)
    return {"message": f"Batch deleted {len(data.ids)} rows"}


@macro_data_router.get("")
def get_macro_data(
    page: int = Query(1),
    pageSize: int = Query(20),
    keyword: str | None = Query(None),
    factorName: str | None = Query(None),
    categoryPath: str | None = Query(None),
    productCategory: str | None = Query(None),
    unit: str | None = Query(None),
    priceType: str | None = Query(None),
    date: str | None = Query(None),
    startDate: str | None = Query(None),
    endDate: str | None = Query(None),
    sortBy: str | None = Query(None),
    sortOrder: str = Query("desc"),
):
    return query_macro_data(
        page=page,
        page_size=pageSize,
        keyword=keyword,
        factor_name=factorName,
        category_path=categoryPath,
        product_category=productCategory,
        unit=unit,
        price_type=priceType,
        date=date,
        start_date=startDate,
        end_date=endDate,
        sort_by=sortBy,
        sort_order=sortOrder,
    )
