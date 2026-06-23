"""
数据钻取路由
从 main.py 拆出，业务逻辑委托给 services.computation.drill_down_manager
"""

import json

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.core.auth import get_current_user
from backend.core.safe_api import safe_api_call
from backend.services.computation.drill_down_manager import (
    DIMENSION_CN_MAP,
    DRILL_DOWN_HIERARCHY,
    DrillDownManager,
    get_top_level_summary,
)

router = APIRouter(dependencies=[Depends(get_current_user)])
drill_manager = DrillDownManager()


@router.get("/hierarchies")
async def api_get_drill_hierarchies():
    def _get_hierarchies():
        hierarchies = {}
        for hierarchy_type, levels in DRILL_DOWN_HIERARCHY.items():
            hierarchies[hierarchy_type] = [
                {"level": level, "level_cn": DIMENSION_CN_MAP.get(level, level), "index": i}
                for i, level in enumerate(levels)
            ]
        return {"data": hierarchies, "error": None, "message": "success"}

    return safe_api_call(_get_hierarchies, error_msg="获取数据钻取层级失败")


@router.get("/top-level")
async def api_get_top_level(
    hierarchy_type: str = Query("业务维度"),
    start_date: str = Query(None),
    end_date: str = Query(None),
    target_field: str = Query("weight"),
):
    return safe_api_call(
        lambda: {
            "data": get_top_level_summary(
                hierarchy_type=hierarchy_type, start_date=start_date, end_date=end_date, target_field=target_field
            ),
            "error": None,
            "message": "success",
        },
        error_msg="获取顶层数据失败",
    )


@router.get("/drill")
async def api_drill_down(
    current_level: str = Query(...),
    filter_value: str = Query(None),
    hierarchy_type: str = Query("业务维度"),
    start_date: str = Query(None),
    end_date: str = Query(None),
    target_field: str = Query("weight"),
    additional_filters: str = Query(None),
):
    try:
        filters = json.loads(additional_filters) if additional_filters else None
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))  # noqa: B904

    return safe_api_call(
        lambda: {
            "data": drill_manager.drill_down(
                current_level=current_level,
                filter_value=filter_value,
                hierarchy_type=hierarchy_type,
                start_date=start_date,
                end_date=end_date,
                target_field=target_field,
                additional_filters=filters,
            ),
            "error": None,
            "message": "success",
        },
        error_msg="数据钻取失败",
    )


@router.get("/drill-up")
async def api_drill_up(current_level: str = Query(...), hierarchy_type: str = Query("业务维度")):
    def _drill_up():
        try:
            return {
                "data": drill_manager.drill_up(current_level=current_level, hierarchy_type=hierarchy_type),
                "error": None,
                "message": "success",
            }
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))  # noqa: B904

    return safe_api_call(_drill_up, error_msg="数据上钻失败")


@router.get("/breadcrumb")
async def api_get_breadcrumb(
    current_level: str = Query(...), filters: str = Query(...), hierarchy_type: str = Query("业务维度")
):
    try:
        filter_dict = json.loads(filters)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))  # noqa: B904

    return safe_api_call(
        lambda: {
            "data": drill_manager.get_breadcrumb(
                current_level=current_level, filters=filter_dict, hierarchy_type=hierarchy_type
            ),
            "error": None,
            "message": "success",
        },
        error_msg="获取面包屑导航失败",
    )


@router.get("/multi-dimension")
async def api_multi_dimension_drill(
    dimensions: str = Query(...),
    filters: str = Query(None),
    start_date: str = Query(None),
    end_date: str = Query(None),
    target_field: str = Query("weight"),
):
    try:
        filter_dict = json.loads(filters) if filters else None
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))  # noqa: B904

    return safe_api_call(
        lambda: {
            "data": drill_manager.multi_dimension_drill(
                dimensions=[d.strip() for d in dimensions.split(",")],
                filters=filter_dict,
                start_date=start_date,
                end_date=end_date,
                target_field=target_field,
            ),
            "error": None,
            "message": "success",
        },
        error_msg="多维钻取失败",
    )
