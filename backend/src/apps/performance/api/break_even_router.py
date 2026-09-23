"""
盈亏平衡分析 API 路由
=====================

层级：Router 层（依赖注入模式）
业务逻辑委托给 BreakEvenService 层。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from backend.src.apps.backtest.infrastructure.break_even_service import BreakEvenService, get_break_even_service
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.schemas.break_even import CalculationParams, ScenarioCreate, ScenarioUpdate

router = APIRouter(prefix="/api/v1/break-even", tags=["break-even-analysis"], dependencies=[Depends(get_current_user)])


@router.post("/calculate")
async def calculate(params: CalculationParams, service: BreakEvenService = Depends(get_break_even_service)):
    """执行盈亏平衡计算（不保存）。"""
    try:
        results = service.calculate(params)
        return {"success": True, "data": results.model_dump()}
    except (ValueError, KeyError, ZeroDivisionError) as e:
        raise HTTPException(status_code=400, detail=f"计算参数错误: {e}") from e
    except Exception as e:
        raise HTTPException(status_code=500, detail="计算失败") from e


@router.get("/scenarios")
async def list_scenarios(
    current_user: dict = Depends(get_current_user),
    service: BreakEvenService = Depends(get_break_even_service),
):
    """获取方案列表。"""
    user_id = current_user.get("sub", "")
    return service.list_scenarios(user_id)


@router.post("/scenarios")
async def create_scenario(
    scenario: ScenarioCreate,
    current_user: dict = Depends(get_current_user),
    service: BreakEvenService = Depends(get_break_even_service),
):
    """创建方案。"""
    user_id = current_user.get("sub", "")
    return service.create_scenario(user_id, scenario.model_dump())


@router.get("/scenarios/{scenario_id}")
async def get_scenario(
    scenario_id: str,
    current_user: dict = Depends(get_current_user),
    service: BreakEvenService = Depends(get_break_even_service),
):
    """获取单个方案。"""
    user_id = current_user.get("sub", "")
    result = service.get_scenario(user_id, scenario_id)
    if not result:
        raise HTTPException(status_code=404, detail="方案不存在")
    return result


@router.put("/scenarios/{scenario_id}")
async def update_scenario(
    scenario_id: str,
    scenario: ScenarioUpdate,
    current_user: dict = Depends(get_current_user),
    service: BreakEvenService = Depends(get_break_even_service),
):
    """更新方案。"""
    user_id = current_user.get("sub", "")
    result = service.update_scenario(user_id, scenario_id, scenario.model_dump(exclude_none=True))
    if not result:
        raise HTTPException(status_code=404, detail="方案不存在")
    return result


@router.delete("/scenarios/{scenario_id}")
async def delete_scenario(
    scenario_id: str,
    current_user: dict = Depends(get_current_user),
    service: BreakEvenService = Depends(get_break_even_service),
):
    """删除方案。"""
    user_id = current_user.get("sub", "")
    success = service.delete_scenario(user_id, scenario_id)
    if not success:
        raise HTTPException(status_code=404, detail="方案不存在")
    return {"success": True, "message": "方案已删除"}
