"""全球供需平衡表 API(2026-07-11 重构)。

设计原则(2026-07-11):
  - 后端只返回原始数据(从独立 SQLite DB 读)
  - 派生指标(自给率/进口依存/出口占比/库存消费比) + YoY + 恒等式校验全部由前端实时计算
  - 拉取/管理功能由 admin 子路由负责(backend/src/apps/crawler/cattle_global/api/balance_sheet_admin.py)

端点:
  GET /api/v1/cattle-global/balance-sheet/countries        - 列出 10 国（非中国）
  GET /api/v1/cattle-global/balance-sheet/{country_code}  - 单国原始数据(无派生)
"""

from __future__ import annotations

import logging
import re
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.apps.crawler.cattle_global.application.handlers.balance_sheet_handler import (
    BalanceSheetHandler,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/balance-sheet", tags=["global-balance-sheet"])

_balance_sheet_handler = BalanceSheetHandler()


class CountryListItem(BaseModel):
    """单国元数据(前端国家选择器用)"""

    code: str = Field(..., description="ISO 2-letter 代码")
    name: str = Field(..., description="中文名")
    nameEn: str = Field(..., description="英文名")
    region: str = Field(..., description="地理区域")
    isEU: bool = Field(..., description="是否欧盟")


class CountryListResponse(BaseModel):
    """GET /balance-sheet/countries 响应"""

    countries: list[CountryListItem]
    dbPath: str
    total: int


class CountryBalanceSheet(BaseModel):
    """GET /balance-sheet/{code} 响应(2026-07-11 重构,仅原始数据)"""

    country: CountryListItem
    years: list[int] = Field(..., description="可用年份(降序)")
    beef: list[dict[str, Any]] = Field(..., description="牛肉原始记录(按年升序,无派生)")
    cattle: list[dict[str, Any]] = Field(default_factory=list, description="活牛原始记录(按年升序)")
    commodity: dict[str, Any] = Field(..., description="商品元数据")
    source: str
    dbPath: str
    note: str


@router.get(
    "/countries",
    response_model=ApiResponse[CountryListResponse],
    summary="列出 10 个目标国家(USDA FAS PS&D 覆盖范围)",
)
async def list_balance_sheet_countries() -> ApiResponse[CountryListResponse]:
    result = _balance_sheet_handler.handle_list_countries()
    data = result["data"]
    return ApiResponse(
        success=True,
        data=CountryListResponse(
            countries=[
                CountryListItem(
                    code=c["code"],
                    name=c["name"],
                    nameEn=c["nameEn"],
                    region=c["region"],
                    isEU=bool(c["isEU"]),
                )
                for c in data["countries"]
            ],
            dbPath=data["dbPath"],
            total=data["total"],
        ),
    )


@router.get(
    "/{country_code}",
    response_model=ApiResponse[CountryBalanceSheet],
    summary="获取某国原始 PS&D 数据(无派生,前端实时计算)",
)
async def get_balance_sheet(country_code: str) -> ApiResponse[CountryBalanceSheet]:
    # 2026-09-02 端到端审计：country_code 仅接受 2 位 ISO 代码，避免 catch-all
    # 吞掉 /balance-sheet/admin/* 等其他前缀（admin 子路由已先注册，此处为纵深防御）。
    if not re.fullmatch(r"[A-Za-z]{2}", country_code or ""):
        raise HTTPException(status_code=422, detail=f"Invalid country_code: {country_code!r}")
    try:
        result = _balance_sheet_handler.handle_get_country(country_code)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    data = result["data"]
    return ApiResponse(
        success=True,
        data=CountryBalanceSheet(
            country=CountryListItem(
                code=data["country"]["code"],
                name=data["country"]["name"],
                nameEn=data["country"]["nameEn"],
                region=data["country"]["region"],
                isEU=bool(data["country"]["isEU"]),
            ),
            years=data["years"],
            beef=data["beef"],
            cattle=data["cattle"],
            commodity=data["commodity"],
            source=data["source"],
            dbPath=data["dbPath"],
            note=data["note"],
        ),
    )
