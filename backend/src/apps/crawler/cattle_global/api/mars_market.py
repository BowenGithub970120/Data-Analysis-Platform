"""MARS 市场数据 API —— FastAPI 路由。

提供 USDA AMS MARS 6 个 Slug 数据查询接口。
端点由父 router include_router 时添加 prefix。
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from backend.src.apps.crawler.cattle_global.db.mars_market_db import MarsMarketDB

router = APIRouter(tags=["MARS 市场数据"])

_db = MarsMarketDB()


# ━━━ 箱装牛肉分割肉价格 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/boxed-beef/cutout")
async def get_boxed_beef_cutout(
    start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
) -> dict[str, Any]:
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

    return {
        "success": True,
        "data": data,
        "series": {name: series_map[name] for name in sorted(cutout_names)},
        "cutout_names": sorted(cutout_names),
        "total": len(data),
    }


# ━━━ 育肥牛拍卖价格 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/feeder-cattle/prices")
async def get_feeder_cattle_prices(
    start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
    weight_class: str | None = Query(None, description="重量段过滤，如 '600-700 lbs'"),
) -> dict[str, Any]:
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

    return {
        "success": True,
        "data": data,
        "series": {wc: series_map[wc] for wc in sorted(weight_classes)},
        "weight_classes": sorted(weight_classes),
        "total": len(data),
    }


# ━━━ 干草价格 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/hay-prices")
async def get_hay_prices(
    start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
    hay_type: str | None = Query(None, description="干草类型过滤，如 'Alfalfa'"),
) -> dict[str, Any]:
    """查询 USDA MARS Hay Prices 干草价格。

    返回按干草类型分组的加权价格序列（$/ton）。

    数据来源：mars_hay_prices 表（cattle_usa.db）。
    """
    data = _db.get_hay_prices(start=start, end=end, hay_type=hay_type)

    # 按 hay_type 分组
    series_map: dict[str, list[dict[str, Any]]] = {}
    hay_types: set[str] = set()
    for item in data:
        ht = item["hay_type"]
        hay_types.add(ht)
        if ht not in series_map:
            series_map[ht] = []
        series_map[ht].append(
            {
                "date": item["report_date"],
                "value": item["price_dollars_per_ton"],
                "hay_class": item["hay_class"],
                "region": item["region"],
            }
        )

    return {
        "success": True,
        "data": data,
        "series": {ht: series_map[ht] for ht in sorted(hay_types)},
        "hay_types": sorted(hay_types),
        "total": len(data),
    }


# ━━━ 周度屠宰 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/weekly-slaughter")
async def get_weekly_slaughter(
    start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
) -> dict[str, Any]:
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

    return {
        "success": True,
        "data": data,
        "series": {cat: series_map[cat] for cat in sorted(categories)},
        "categories": sorted(categories),
        "total": len(data),
    }


# ━━━ 包装厂利润 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/packer-margins")
async def get_packer_margins(
    start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
) -> dict[str, Any]:
    """查询 USDA MARS Packer Margins 包装厂利润数据。

    返回按利润类型分组的包装厂利润序列（$/head）。

    数据来源：mars_packer_margins 表（cattle_usa.db）。
    """
    data = _db.get_packer_margins(start=start, end=end)

    # 按 margin_type 分组
    series_map: dict[str, list[dict[str, Any]]] = {}
    margin_types: set[str] = set()
    for item in data:
        mt = item["margin_type"]
        margin_types.add(mt)
        if mt not in series_map:
            series_map[mt] = []
        series_map[mt].append(
            {
                "date": item["report_date"],
                "value": item["price_dollars_per_head"],
            }
        )

    return {
        "success": True,
        "data": data,
        "series": {mt: series_map[mt] for mt in sorted(margin_types)},
        "margin_types": sorted(margin_types),
        "total": len(data),
    }


# ━━━ 育肥成本 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/feedlot-cost")
async def get_feedlot_cost(
    start: str | None = Query(None, description="起始日期（YYYY-MM-DD）"),
    end: str | None = Query(None, description="结束日期（YYYY-MM-DD）"),
) -> dict[str, Any]:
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

    return {
        "success": True,
        "data": data,
        "series": {ct: series_map[ct] for ct in sorted(cost_types)},
        "cost_types": sorted(cost_types),
        "total": len(data),
    }
