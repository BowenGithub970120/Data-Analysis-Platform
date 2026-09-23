"""综合价格数据上下文 - DDD API 控制器

命名约定：
  - market_price_router: 综合价格数据（/api/v1/market-data/prices/*）
"""

from __future__ import annotations

# ── router 注册元信息（声明式配置，被 router_registry 消费）──
__router_meta__ = {
    "market_price_router": {"domain": "MarketData"},
}

import logging

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from backend.src.apps.market_data.infrastructure.market.market_price_service import (
    batch_delete_prices,
    delete_price,
    get_distinct_all,
    query_prices,
    query_products,
)
from backend.src.shared.core.auth import get_current_user

logger = logging.getLogger(__name__)

from backend.src.apps import ROUTER_PREFIX

market_price_router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/market-data/prices", tags=["综合价格数据"], dependencies=[Depends(get_current_user)]
)


class BatchDeleteRequest(BaseModel):
    ids: list[int] = Field(..., min_length=1)


# ── 产品查询 ──────────────────────────────────────────────────────────────


@market_price_router.get("/products")
def get_market_products(
    page: int = Query(1),
    pageSize: int = Query(20),
    keyword: str | None = Query(None),
    dataSource: str | None = Query(None),
    productCategory: str | None = Query(None),
    origin: str | None = Query(None),
    feedingMode: str | None = Query(None),
    productName: str | None = Query(None),
    skuCode: str | None = Query(None),
    sortBy: str | None = Query(None),
    sortOrder: str = Query("desc"),
):
    return query_products(
        page=page,
        page_size=pageSize,
        keyword=keyword,
        data_source=dataSource,
        product_category=productCategory,
        origin=origin,
        feeding_mode=feedingMode,
        product_name=productName,
        sku_code=skuCode,
        sort_by=sortBy,
        sort_order=sortOrder,
    )


# ── 价格查询 ──────────────────────────────────────────────────────────────


@market_price_router.get("")
def get_market_prices(
    page: int = Query(1),
    pageSize: int = Query(20),
    keyword: str | None = Query(None),
    dataSource: str | None = Query(None),
    skuCode: str | None = Query(None),
    factoryCode: str | None = Query(None),
    origin: str | None = Query(None),
    feedingMode: str | None = Query(None),
    productCategory: str | None = Query(None),
    productName: str | None = Query(None),
    supplyType: str | None = Query(None),
    priceType: str | None = Query(None),
    currencyType: str | None = Query(None),
    grade: str | None = Query(None),
    updatedAt: str | None = Query(None),
    startDate: str | None = Query(None),
    endDate: str | None = Query(None),
    sortBy: str | None = Query(None),
    sortOrder: str = Query("desc"),
    cursorDate: str | None = Query(None, description="游标分页：上一页最后一条记录的 date"),
    cursorId: int | None = Query(None, description="游标分页：上一页最后一条记录的 id"),
):
    return query_prices(
        page=page,
        page_size=pageSize,
        keyword=keyword,
        data_source=dataSource,
        sku_code=skuCode,
        factory_code=factoryCode,
        origin=origin,
        feeding_mode=feedingMode,
        product_category=productCategory,
        product_name=productName,
        supply_type=supplyType,
        price_type=priceType,
        currency_type=currencyType,
        grade=grade,
        updated_at=updatedAt,
        start_date=startDate,
        end_date=endDate,
        sort_by=sortBy,
        sort_order=sortOrder,
        cursor_date=cursorDate,
        cursor_id=cursorId,
    )


@market_price_router.post("/batch-delete")
def batch_delete_market_prices(data: BatchDeleteRequest):
    batch_delete_prices(data.ids)
    return {"message": "批量删除成功"}


@market_price_router.delete("/{price_id}")
def delete_market_price(price_id: int):
    delete_price(price_id)
    return {"message": "删除成功"}


# ── 筛选项 ────────────────────────────────────────────────────────────────


@market_price_router.get("/distinct-all")
def get_market_distinct_all(
    productCategory: str | None = Query(None),
    origin: str | None = Query(None),
    factoryCode: str | None = Query(None),
    productName: str | None = Query(None),
    dataSource: str | None = Query(None),
):
    return get_distinct_all(
        product_category=productCategory,
        origin=origin,
        factory_code=factoryCode,
        product_name=productName,
        data_source=dataSource,
    )
