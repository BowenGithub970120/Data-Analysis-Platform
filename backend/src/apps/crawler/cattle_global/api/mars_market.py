"""MARS 市场数据 API —— FastAPI 路由。

提供 USDA AMS MARS 4 个 Slug 数据查询接口。
端点由父 router include_router 时添加 prefix。
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from backend.src.apps.crawler.cattle_global.api.schemas import ApiResponse
from backend.src.apps.crawler.cattle_global.db.mars_market_db import MarsMarketDB

router = APIRouter(tags=["MARS 市场数据"])

_db = MarsMarketDB()


# ━━━ 数据容器模型 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class BoxedBeefData(BaseModel):
    """箱装牛肉分割肉价格数据容器。"""

    items: list[dict[str, Any]] = Field(default_factory=list)
    series: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    cutout_names: list[str] = Field(default_factory=list)
    total: int = 0


class FeederCattleData(BaseModel):
    """育肥牛拍卖价格数据容器。"""

    items: list[dict[str, Any]] = Field(default_factory=list)
    series: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    weight_classes: list[str] = Field(default_factory=list)
    total: int = 0


class WeeklySlaughterData(BaseModel):
    """周度屠宰数据容器。"""

    items: list[dict[str, Any]] = Field(default_factory=list)
    series: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    categories: list[str] = Field(default_factory=list)
    total: int = 0


class FeedlotCostData(BaseModel):
    """育肥成本数据容器。"""

    items: list[dict[str, Any]] = Field(default_factory=list)
    series: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    cost_types: list[str] = Field(default_factory=list)
    total: int = 0


# ━━━ 箱装牛肉分割肉价格 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/boxed-beef/cutout")
async def get_boxed_beef_cutout(
    start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
) -> ApiResponse[BoxedBeefData]:
    """查询 USDA MARS Boxed Beef Cutout 分割肉价格。

    返回 Choice/Select 等各分割部位的 cutout_value 价格序列（$/cwt）。

    数据来源：mars_boxed_beef 表（cattle_usa.db）。
    """
    data = _db.get_boxed_beef(start=start, end=end)

    # 按 cutout_name 分组，方便前端直接渲染多折线图
    series_map: dict[str, list[dict[str, Any]]] = {}
    cutout_names: set[str] = set()
    for item in data:
        name = item["cutout_name"]
        cutout_names.add(name)
        if name not in series_map:
            series_map[name] = []
        series_map[name].append(
            {
                "date": item["report_date"],
                "value": item["price_dollars_per_cwt"],
                "load_count": item["load_count"],
            }
        )

    return ApiResponse(
        success=True,
        data=BoxedBeefData(
            items=data,
            series={name: series_map[name] for name in sorted(cutout_names)},
            cutout_names=sorted(cutout_names),
            total=len(data),
        ),
    )


# ━━━ 育肥牛拍卖价格 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/feeder-cattle/prices")
async def get_feeder_cattle_prices(
    start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
    weight_class: str | None = Query(None, description="重量段过滤，如 '600-700 lbs'"),
) -> ApiResponse[FeederCattleData]:
    """查询 USDA MARS Feeder Cattle 育肥牛拍卖价格。

    返回按重量段分组的加权均价序列（$/cwt）。

    数据来源：mars_feeder_cattle 表（cattle_usa.db）。
    """
    data = _db.get_feeder_cattle(start=start, end=end, weight_class=weight_class)

    # 按 weight_class 分组
    series_map: dict[str, list[dict[str, Any]]] = {}
    weight_classes: set[str] = set()
    for item in data:
        wc = item["weight_class"]
        weight_classes.add(wc)
        if wc not in series_map:
            series_map[wc] = []
        series_map[wc].append(
            {
                "date": item["report_date"],
                "value": item["price_dollars_per_cwt"],
                "head_count": item["head_count"],
                "state": item["state"],
            }
        )

    return ApiResponse(
        success=True,
        data=FeederCattleData(
            items=data,
            series={wc: series_map[wc] for wc in sorted(weight_classes)},
            weight_classes=sorted(weight_classes),
            total=len(data),
        ),
    )


# ━━━ 周度屠宰 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/weekly-slaughter")
async def get_weekly_slaughter(
    start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
) -> ApiResponse[WeeklySlaughterData]:
    """查询 USDA MARS Weekly Slaughter 周度屠宰数据。

    返回按物种/类别分组的周度屠宰头数序列。

    数据来源：mars_weekly_slaughter 表（cattle_usa.db）。
    """
    data = _db.get_weekly_slaughter(start=start, end=end)

    # 按 category 分组
    series_map: dict[str, list[dict[str, Any]]] = {}
    categories: set[str] = set()
    for item in data:
        cat = item["category"]
        categories.add(cat)
        if cat not in series_map:
            series_map[cat] = []
        series_map[cat].append(
            {
                "date": item["report_date"],
                "value": item["head_count"],
                "species": item["species"],
            }
        )

    return ApiResponse(
        success=True,
        data=WeeklySlaughterData(
            items=data,
            series={cat: series_map[cat] for cat in sorted(categories)},
            categories=sorted(categories),
            total=len(data),
        ),
    )


# ━━━ 育肥成本 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/feedlot-cost")
async def get_feedlot_cost(
    start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
) -> ApiResponse[FeedlotCostData]:
    """查询 USDA MARS Feedlot Cost 育肥成本数据。

    返回按成本类型分组的育肥成本序列（$/head 和 $/cwt）。

    数据来源：mars_feedlot_cost 表（cattle_usa.db）。
    """
    data = _db.get_feedlot_cost(start=start, end=end)

    # 按 cost_type 分组
    series_map: dict[str, list[dict[str, Any]]] = {}
    cost_types: set[str] = set()
    for item in data:
        ct = item["cost_type"]
        cost_types.add(ct)
        if ct not in series_map:
            series_map[ct] = []
        series_map[ct].append(
            {
                "date": item["report_date"],
                "value": item["cost_dollars_per_head"],
                "value_per_cwt": item["cost_dollars_per_cwt"],
                "cost_category": item["cost_category"],
            }
        )

    return ApiResponse(
        success=True,
        data=FeedlotCostData(
            items=data,
            series={ct: series_map[ct] for ct in sorted(cost_types)},
            cost_types=sorted(cost_types),
            total=len(data),
        ),
    )


# ━━━ 直接屠宰牛交易（v2.1 新增） ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class DirectSlaughterData(BaseModel):
    """直接屠宰牛交易数据容器。"""

    items: list[dict[str, Any]] = Field(default_factory=list)
    series: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    categories: list[str] = Field(default_factory=list)
    total: int = 0


@router.get("/direct-slaughter")
async def get_direct_slaughter(
    start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
    category: str | None = Query(None, description="类别筛选"),
) -> ApiResponse[DirectSlaughterData]:
    """查询 USDA MARS Direct Slaughter 直接屠宰牛交易数据。

    返回按类别分组的交易价格序列（$/cwt）、头数和均重。

    数据来源：ams_lmr_cattle_prices 原始表（cattle_usa.db，LMR 直接屠宰报告，日度 slug 2466/2481/2482）。
    """
    data = _db.get_direct_slaughter(start=start, end=end, category=category)

    series_map: dict[str, list[dict[str, Any]]] = {}
    categories: set[str] = set()
    for item in data:
        cat = item["category"]
        categories.add(cat)
        if cat not in series_map:
            series_map[cat] = []
        series_map[cat].append(
            {
                "date": item["report_date"],
                "price": item["price_dollars_per_cwt"],
                "head_count": item["head_count"],
                "avg_weight_lbs": item["avg_weight_lbs"],
                "price_type": item["price_type"],
                "change_prev_week": item.get("change_prev_week"),
                "change_prev_year": item.get("change_prev_year"),
            }
        )

    return ApiResponse(
        success=True,
        data=DirectSlaughterData(
            items=data,
            series={cat: series_map[cat] for cat in sorted(categories)},
            categories=sorted(categories),
            total=len(data),
        ),
    )


# ━━━ 每日活牛交易汇总（v2.1 新增） ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class DailySummaryData(BaseModel):
    """每日活牛交易汇总数据容器。"""

    items: list[dict[str, Any]] = Field(default_factory=list)
    series: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    states: list[str] = Field(default_factory=list)
    total: int = 0


@router.get("/daily-summary")
async def get_daily_summary(
    start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
    state: str | None = Query(None, description="州筛选"),
) -> ApiResponse[DailySummaryData]:
    """查询 USDA MARS Daily Summary 每日活牛交易汇总数据。

    返回按州分组的日交易头数、均价（$/cwt）和均重。

    数据来源：ams_lmr_cattle_prices 原始表（查询层聚合，不落库加工数据；日度 slug 2466/2481/2482）。
    """
    data = _db.get_daily_summary(start=start, end=end, state=state)

    series_map: dict[str, list[dict[str, Any]]] = {}
    states: set[str] = set()
    for item in data:
        st = item["state"]
        states.add(st)
        if st not in series_map:
            series_map[st] = []
        series_map[st].append(
            {
                "date": item["report_date"],
                "category": item["category"],
                "head_count": item["head_count"],
                "avg_price": item["avg_price_dollars_per_cwt"],
                "avg_weight_lbs": item["avg_weight_lbs"],
            }
        )

    return ApiResponse(
        success=True,
        data=DailySummaryData(
            items=data,
            series={st: series_map[st] for st in sorted(states)},
            states=sorted(states),
            total=len(data),
        ),
    )
