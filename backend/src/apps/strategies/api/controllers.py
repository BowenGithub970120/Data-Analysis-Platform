"""策略研究上下文 - API 控制器"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.src.apps import ROUTER_PREFIX
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

from ..domain.entities import StrategyType
from ..domain.services import StrategyService
from ..infrastructure.repositories import InMemoryStrategyRepository
from .schemas import StrategyCreate, StrategyListResponse, StrategyPromote, StrategyResponse, StrategyUpdate

router = APIRouter(prefix=f"{ROUTER_PREFIX}/strategies", tags=["策略管理"], dependencies=[Depends(get_current_user)])

# 依赖注入（InMemoryStrategyRepository 使用同步方法，无需 await）
strategy_service = StrategyService()
strategy_repo = InMemoryStrategyRepository()


@router.post("/", response_model=StrategyResponse, summary="创建策略")
@require_perm_async("strategies:strategy:add")
async def create_strategy(request: StrategyCreate, created_by: int | None = None):
    """创建新的量化交易策略"""
    # 解析策略类型
    try:
        strategy_type = StrategyType(request.strategy_type)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"无效的策略类型: {request.strategy_type}") from None

    # 创建策略
    strategy = strategy_service.create_strategy(
        name=request.name,
        code=request.code,
        strategy_type=strategy_type,
        market_type=request.market_type,
        parameters=request.parameters or {},
        created_by=created_by,
    )

    # 持久化（同步方法，无需 await）
    strategy_repo.create(strategy)

    return StrategyResponse(
        id=strategy.id,
        name=strategy.name,
        code=strategy.code,
        strategy_type=strategy.strategy_type.value,
        market_type=strategy.market_type,
        parameters=strategy.parameters,
        status=strategy.status.value,
        created_at=strategy.created_at,
        updated_at=strategy.updated_at,
        created_by=strategy.created_by,
    )


@router.get("/", response_model=StrategyListResponse, summary="获取策略列表")
async def list_strategies(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    status: str | None = Query(None, description="策略状态"),
    strategy_type: str | None = Query(None, description="策略类型"),
):
    """获取策略列表，支持分页和过滤"""
    strategies = strategy_repo.list_all(
        page=page,
        page_size=page_size,
        status=status,
        strategy_type=strategy_type,
    )
    total = strategy_repo.count(
        status=status,
        strategy_type=strategy_type,
    )

    items = [
        StrategyResponse(
            id=s.id,
            name=s.name,
            code=s.code,
            strategy_type=s.strategy_type.value,
            market_type=s.market_type,
            parameters=s.parameters,
            status=s.status.value,
            created_at=s.created_at,
            updated_at=s.updated_at,
            created_by=s.created_by,
        )
        for s in strategies
    ]

    return StrategyListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
    )


@router.get("/{strategy_id}", response_model=StrategyResponse, summary="获取策略详情")
async def get_strategy(strategy_id: int):
    """根据ID获取策略详情"""
    strategy = strategy_repo.get_by_id(strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="策略不存在")

    return StrategyResponse(
        id=strategy.id,
        name=strategy.name,
        code=strategy.code,
        strategy_type=strategy.strategy_type.value,
        market_type=strategy.market_type,
        parameters=strategy.parameters,
        status=strategy.status.value,
        created_at=strategy.created_at,
        updated_at=strategy.updated_at,
        created_by=strategy.created_by,
    )


@router.put("/{strategy_id}", response_model=StrategyResponse, summary="更新策略")
@require_perm_async("strategies:strategy:edit")
async def update_strategy(strategy_id: int, request: StrategyUpdate):
    """更新策略信息"""
    strategy = strategy_repo.get_by_id(strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="策略不存在")

    # 更新字段
    if request.name is not None:
        strategy.name = request.name
    if request.code is not None:
        strategy.code = request.code
    if request.parameters is not None:
        strategy.parameters = request.parameters

    strategy.updated_at = datetime.now()
    strategy_repo.update(strategy)

    return StrategyResponse(
        id=strategy.id,
        name=strategy.name,
        code=strategy.code,
        strategy_type=strategy.strategy_type.value,
        market_type=strategy.market_type,
        parameters=strategy.parameters,
        status=strategy.status.value,
        created_at=strategy.created_at,
        updated_at=strategy.updated_at,
        created_by=strategy.created_by,
    )


@router.post("/{strategy_id}/activate", response_model=StrategyResponse, summary="激活策略")
@require_perm_async("strategies:strategy:activate")
async def activate_strategy(strategy_id: int):
    """激活策略，使其可以执行"""
    strategy = strategy_repo.get_by_id(strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="策略不存在")

    strategy_service.activate_strategy(strategy)
    strategy_repo.update(strategy)

    return StrategyResponse(
        id=strategy.id,
        name=strategy.name,
        code=strategy.code,
        strategy_type=strategy.strategy_type.value,
        market_type=strategy.market_type,
        parameters=strategy.parameters,
        status=strategy.status.value,
        created_at=strategy.created_at,
        updated_at=strategy.updated_at,
        created_by=strategy.created_by,
    )


@router.post("/{strategy_id}/pause", response_model=StrategyResponse, summary="暂停策略")
@require_perm_async("strategies:strategy:pause")
async def pause_strategy(strategy_id: int, reason: str | None = None):
    """暂停策略执行"""
    strategy = strategy_repo.get_by_id(strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="策略不存在")

    strategy_service.pause_strategy(strategy, reason)
    strategy_repo.update(strategy)

    return StrategyResponse(
        id=strategy.id,
        name=strategy.name,
        code=strategy.code,
        strategy_type=strategy.strategy_type.value,
        market_type=strategy.market_type,
        parameters=strategy.parameters,
        status=strategy.status.value,
        created_at=strategy.created_at,
        updated_at=strategy.updated_at,
        created_by=strategy.created_by,
    )


@router.delete("/{strategy_id}", summary="删除策略")
@require_perm_async("strategies:strategy:delete")
async def delete_strategy(strategy_id: int):
    """删除策略"""
    success = strategy_repo.delete(strategy_id)
    if not success:
        raise HTTPException(status_code=404, detail="策略不存在")
    return {"success": True, "message": "策略删除成功"}


@router.post("/{strategy_id}/promote", response_model=StrategyResponse, summary="推进策略状态")
@require_perm_async("strategies:strategy:promote")
async def promote_strategy(strategy_id: int, request: StrategyPromote):
    """推进策略生命周期状态（backtesting→paper→live_ready→active 等）"""
    strategy = strategy_repo.get_by_id(strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="策略不存在")

    target = request.target_status
    try:
        if target == "paper":
            strategy.start_paper()
        elif target == "live_ready":
            strategy.ready_for_live()
        elif target == "active":
            strategy.activate()
        elif target == "paused":
            strategy.pause()
        elif target == "archived":
            strategy.archive()
        elif target == "draft":
            strategy.resume() if strategy.status.value == "paused" else None
            if strategy.status.value == "paused":
                strategy.resume()
            else:
                raise ValueError(f"无法从 {strategy.status.value} 转换到 draft")
        else:
            raise ValueError(f"不支持的目标状态: {target}")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from None

    strategy_repo.update(strategy)

    return StrategyResponse(
        id=strategy.id,
        name=strategy.name,
        code=strategy.code,
        strategy_type=strategy.strategy_type.value,
        market_type=strategy.market_type,
        parameters=strategy.parameters,
        status=strategy.status.value,
        created_at=strategy.created_at,
        updated_at=strategy.updated_at,
        created_by=strategy.created_by,
    )
