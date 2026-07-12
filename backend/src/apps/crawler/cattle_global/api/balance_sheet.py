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
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.src.apps.crawler.cattle_global.infrastructure.db.global_psd_db import (
    get_db_path,
    init_schema,
)
from backend.src.apps.crawler.cattle_global.infrastructure.db.global_psd_repository import (
    GlobalPsdRepository,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.balance_sheet.data_source import (
    build_raw_balance_sheet_from_db,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/balance-sheet", tags=["global-balance-sheet"])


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
    response_model=CountryListResponse,
    summary="列出 10 个目标国家(USDA FAS PS&D 覆盖范围)",
)
async def list_balance_sheet_countries() -> CountryListResponse:
    init_schema()
    repo = GlobalPsdRepository()
    countries = repo.list_countries()
    return CountryListResponse(
        countries=[
            CountryListItem(
                code=c["iso_code"],
                name=c["name_zh"],
                nameEn=c["name_en"],
                region=c["region"],
                isEU=bool(c["is_eu"]),
            )
            for c in countries
        ],
        dbPath=str(get_db_path()),
        total=len(countries),
    )


@router.get(
    "/{country_code}",
    response_model=CountryBalanceSheet,
    summary="获取某国原始 PS&D 数据(无派生,前端实时计算)",
)
async def get_balance_sheet(country_code: str) -> CountryBalanceSheet:
    iso = country_code.upper()
    init_schema()
    repo = GlobalPsdRepository()

    # 1. 校验国家
    countries = {c["iso_code"]: c for c in repo.list_countries()}
    if iso not in countries:
        raise HTTPException(
            status_code=404,
            detail=f"Country '{country_code}' not in target list. Available: {sorted(countries.keys())}",
        )
    country_meta = countries[iso]

    # 2. 取商品元数据
    commodities = repo.list_commodities()
    if not commodities:
        raise HTTPException(status_code=500, detail="No commodities in DB (run admin pull first)")
    commodity = commodities[0]

    # 3. 读牛肉原始数据 (0111000)
    raw_records = build_raw_balance_sheet_from_db(iso)
    years = sorted({r.year for r in raw_records}, reverse=True)

    # 4. 读活牛原始数据 (0011000)
    from backend.src.apps.crawler.cattle_global.infrastructure.services.balance_sheet.cattle_data_source import (
        build_cattle_balance_sheet_from_db,
    )

    cattle_records = build_cattle_balance_sheet_from_db(iso)

    return CountryBalanceSheet(
        country=CountryListItem(
            code=country_meta["iso_code"],
            name=country_meta["name_zh"],
            nameEn=country_meta["name_en"],
            region=country_meta["region"],
            isEU=bool(country_meta["is_eu"]),
        ),
        years=years,
        beef=[r.to_dict() for r in raw_records],
        cattle=[r.to_dict() for r in cattle_records],
        commodity=commodity,
        source="USDA FAS PS&D (stored in SQLite, computed on frontend)",
        dbPath=str(get_db_path()),
        note="",
    )
