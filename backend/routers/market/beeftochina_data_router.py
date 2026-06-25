"""
必孚数据 Router — 仅保留参数校验 → 调用 service → 返回结果

业务逻辑已移至 backend.services.market.beeftochina_data_service
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.core.auth import get_current_user
from backend.services.market.beeftochina_data_service import (
    batch_delete_products,
    create_product,
    delete_product,
    get_distinct_all,
    get_product,
    get_statistics,
    query_products,
    update_product,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["beeftochina-data"], dependencies=[Depends(get_current_user)])


class PriceCreate(BaseModel):
    """牛肉行情数据创建模型（英文字段名，中文别名兼容已有前端）"""

    model_config = {"populate_by_name": True}

    supply_type: str | None = Field(None, alias="供货类型")
    origin: str | None = Field(None, alias="产地")
    part: str | None = Field(None, alias="部位")
    price: float | None = Field(None)
    currency_type: str | None = Field(None, alias="货币类型")
    grade: str | None = Field(None)
    update_time: str | None = Field(None, alias="更新时间")
    factory_number: str | None = Field(None, alias="厂号")
    feeding_method: str | None = Field(None, alias="饲养方式")


class PriceUpdate(BaseModel):
    """牛肉行情数据更新模型（英文字段名，中文别名兼容已有前端）"""

    model_config = {"populate_by_name": True}

    supply_type: str | None = Field(None, alias="供货类型")
    origin: str | None = Field(None, alias="产地")
    part: str | None = Field(None, alias="部位")
    price: float | None = Field(None)
    currency_type: str | None = Field(None, alias="货币类型")
    grade: str | None = Field(None)
    update_time: str | None = Field(None, alias="更新时间")
    factory_number: str | None = Field(None, alias="厂号")
    feeding_method: str | None = Field(None, alias="饲养方式")


class BatchDeleteRequest(BaseModel):
    ids: list[int] = Field(..., min_length=1)


@router.get("/products")
def get_beefo_products(
    page: int = Query(1),
    pageSize: int = Query(20),
    keyword: str | None = Query(None),
    supplyType: str | None = Query(None),
    location: str | None = Query(None),
    part: str | None = Query(None),
    grade: str | None = Query(None),
    factoryNumber: str | None = Query(None),
    feedingMethod: str | None = Query(None),
    currencyType: str | None = Query(None),
    updatedAt: str | None = Query(None),
    dateFrom: str | None = Query(None),
    dateTo: str | None = Query(None),
    priceMin: float | None = Query(None),
    priceMax: float | None = Query(None),
    sortBy: str | None = Query(None),
    sortOrder: str = Query("desc"),
):
    return query_products(
        page=page,
        page_size=pageSize,
        keyword=keyword,
        supply_type=supplyType,
        location=location,
        part=part,
        grade=grade,
        factory_number=factoryNumber,
        feeding_method=feedingMethod,
        currency_type=currencyType,
        updated_at=updatedAt,
        date_from=dateFrom,
        date_to=dateTo,
        price_min=priceMin,
        price_max=priceMax,
        sort_by=sortBy,
        sort_order=sortOrder,
    )


@router.post("/products")
def create_beefo_product(data: PriceCreate):
    d = data.model_dump(by_alias=True, exclude_none=True)
    return create_product(d)


@router.post("/products/batch-delete")
def batch_delete_beefo_products(data: BatchDeleteRequest):
    batch_delete_products(data.ids)
    return {"message": "批量删除成功"}


@router.get("/distinct-all")
def get_beefo_distinct_all():
    return get_distinct_all()


@router.get("/statistics")
def get_beefo_statistics():
    return get_statistics()


@router.get("/products/{product_id}")
def get_beefo_product(product_id: int):
    result = get_product(product_id)
    if not result:
        raise HTTPException(status_code=404, detail="产品不存在")
    return result


@router.put("/products/{product_id}")
def update_beefo_product(product_id: int, data: PriceUpdate):
    d = data.model_dump(by_alias=True, exclude_none=True)
    return update_product(product_id, d)


@router.delete("/products/{product_id}")
def delete_beefo_product(product_id: int):
    delete_product(product_id)
    return {"message": "删除成功"}
