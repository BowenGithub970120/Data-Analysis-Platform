"""仪表盘 API 控制器"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from backend.core.auth import get_current_user
from backend.core.helpers import extract_user_id as _user_id

from ..application.query_handlers import get_dashboard_overview

router = APIRouter(
    prefix="/api/v1/quant/dashboard",
    tags=["仪表盘"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/overview", summary="仪表盘概览")
async def overview(request: Request):
    """聚合策略/模拟交易/回测/通知的关键指标"""
    uid = _user_id(request)
    data = await get_dashboard_overview(uid)
    return {"data": data}
