"""仪表盘 API 控制器"""

from fastapi import APIRouter, Depends, Request

from backend.src.apps import ROUTER_PREFIX
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.helpers import extract_user_id as _user_id
from backend.src.shared.core.responses import success

from ..application.query_handlers import get_dashboard_overview
from .schemas import DashboardOverview

router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/quant/dashboard",
    tags=["仪表盘"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/overview", summary="仪表盘概览")
async def overview(request: Request):
    """聚合策略/模拟交易/回测/通知的关键指标"""
    uid = _user_id(request)
    overview_data = DashboardOverview.model_validate(await get_dashboard_overview(uid))
    return success(data=overview_data.model_dump(), message="获取仪表盘概览成功")
