"""Console 大屏 API 控制器

提供 /api/v1/dashboard/console-summary 端点，
聚合 KPI 指标和地图气泡数据供前端大屏首屏使用。
"""

import logging

from fastapi import APIRouter, Depends

from backend.src.apps import ROUTER_PREFIX
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.responses import success

from ..application.console_query_handler import get_console_summary
from .schemas import ConsoleSummary

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/dashboard",
    tags=["仪表盘-大屏"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/console-summary", summary="Console 大屏摘要数据")
async def console_summary():
    """聚合全球肉牛产业 KPI + 地图数据，供 /dashboard/console 大屏使用。

    返回结构:
    - kpi: 5 个核心指标（产量/贸易/进口/CPI/价格指数）
    - map_data: 15 个主要产牛国气泡数据
    """
    try:
        summary = ConsoleSummary.model_validate(await get_console_summary())
        return success(data=summary.model_dump(), message="获取大屏摘要数据成功")
    except Exception as e:
        logger.error("Console summary API failed", exc_info=True)
        return success(data={"kpi": {}, "map_data": []}, message=f"获取大屏数据失败: {e}")
