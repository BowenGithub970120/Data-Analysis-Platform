"""
量化策略管理 API 路由
===================

分层架构版本 - 使用 Service 层。

所有接口挂载于 /api/strategy/*
认证：使用 request.state.user_id，缺失时自动降级到开发用户。
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from backend.src.apps import ROUTER_PREFIX
from backend.src.apps.strategies.domain.entities import StrategyStatus
from backend.src.apps.strategies.infrastructure.strategy_service import StrategyService, get_strategy_service
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.helpers import extract_user_id as _user_id
from backend.src.shared.core.permissions import require_perm_async
from backend.src.shared.schemas.strategy import (
    StrategyCreateRequest,
    StrategyPromoteRequest,
    StrategyUpdateRequest,
    VersionCompareRequest,
    VersionRollbackRequest,
    VersionSaveRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{ROUTER_PREFIX}/strategy", tags=["量化策略管理"], dependencies=[Depends(get_current_user)])


# ── 路由端点（使用 Service 层）──────────────────────────────────


@router.get("/registry")
async def get_strategy_registry(
    service: StrategyService = Depends(get_strategy_service),
    category: str | None = Query(None, description="按类别筛选"),
    source: str | None = Query(None, description="按来源筛选"),
    keyword: str | None = Query(None, description="关键词搜索"),
):
    """统一策略注册表"""
    return service.get_strategy_registry(category, source, keyword)


@router.get("/bridge/library")
async def list_bridge_library_strategies(
    service: StrategyService = Depends(get_strategy_service),
    category: str | None = Query(None),
    keyword: str | None = Query(None),
):
    """获取桥接策略库列表"""
    return service.get_bridge_library_strategies(category, keyword)


@router.get("/list")
async def list_strategies(
    request: Request,
    service: StrategyService = Depends(get_strategy_service),
    status: str | None = Query(None),
    asset_class: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    scope: str = Query("mine", description="mine=仅自己 / system=仅预置 / all=自己+预置"),
):
    """列出当前用户的策略"""
    uid = _user_id(request)
    # 状态过滤必须校验，不能把任意字符串直接丢给仓储做 `==` 精确匹配 ——
    # 那样拼错一个词（如 status=ready）只会静默返回 0 条，看起来像"没有策略"。
    # 历史词（ready_for_backtest 等）归一到等价状态，真正未知的值直接 422，
    # 与写路径（PUT /{id} 的 status 校验器）保持同一条口径。
    if status is not None:
        parsed = StrategyStatus.parse_strict(status)
        if parsed is None:
            raise HTTPException(422, f"无效的策略状态: {status}") from None
        status = parsed.value
    return service.list_strategies(uid, status, asset_class, limit, offset, scope)


@router.get("/bridge/library/{strategy_id}")
async def get_bridge_library_strategy(
    strategy_id: str,
    service: StrategyService = Depends(get_strategy_service),
):
    """获取桥接策略详情"""
    return service.get_bridge_library_strategy(strategy_id)


@router.post("")
@require_perm_async("quant-analysis:strategy:add")
async def create_strategy(
    request: Request,
    body: StrategyCreateRequest,
    service: StrategyService = Depends(get_strategy_service),
):
    """创建新策略"""
    uid = _user_id(request)
    return service.create_strategy(uid, body)


@router.get("/{strategy_id}")
async def get_strategy(
    strategy_id: str,
    request: Request,
    service: StrategyService = Depends(get_strategy_service),
):
    """获取策略详情"""
    uid = _user_id(request)
    return service.get_strategy(strategy_id, uid)


@router.put("/{strategy_id}")
@require_perm_async("quant-analysis:strategy:edit")
async def update_strategy(
    strategy_id: str,
    request: Request,
    body: StrategyUpdateRequest,
    service: StrategyService = Depends(get_strategy_service),
):
    """更新策略"""
    uid = _user_id(request)
    return service.update_strategy(strategy_id, uid, body)


@router.delete("/{strategy_id}")
@require_perm_async("quant-analysis:strategy:delete")
async def delete_strategy(
    strategy_id: str,
    request: Request,
    service: StrategyService = Depends(get_strategy_service),
):
    """硬删除策略（级联删除版本历史，不可恢复）"""
    uid = _user_id(request)
    return service.delete_strategy(strategy_id, uid)


@router.post("/{strategy_id}/promote")
@require_perm_async("quant-analysis:strategy:edit")
async def promote_strategy(
    strategy_id: str,
    request: Request,
    body: StrategyPromoteRequest,
    service: StrategyService = Depends(get_strategy_service),
):
    """推进策略生命周期状态（draft→backtesting→pass→paper→live_ready→active…）

    非法迁移返回 400 并在 detail 中回吐允许的源状态集合。
    """
    uid = _user_id(request)
    return service.promote_strategy(strategy_id, uid, body)


@router.get("/{strategy_id}/versions")
async def list_versions(
    strategy_id: str,
    request: Request,
    service: StrategyService = Depends(get_strategy_service),
    limit: int = Query(20, ge=1, le=100),
):
    """列出策略的所有版本"""
    uid = _user_id(request)
    return service.list_versions(strategy_id, uid, limit)


@router.post("/{strategy_id}/versions")
@require_perm_async("quant-analysis:strategy:save")
async def save_version(
    strategy_id: str,
    request: Request,
    body: VersionSaveRequest,
    service: StrategyService = Depends(get_strategy_service),
):
    """保存策略版本"""
    uid = _user_id(request)
    return service.save_version(strategy_id, uid, body)


@router.post("/{strategy_id}/rollback")
@require_perm_async("quant-analysis:strategy:version")
async def rollback_version(
    strategy_id: str,
    request: Request,
    body: VersionRollbackRequest,
    service: StrategyService = Depends(get_strategy_service),
):
    """回滚到指定版本"""
    uid = _user_id(request)
    return service.rollback_version(strategy_id, uid, body)


@router.get("/{strategy_id}/versions/{version_id}/code")
async def get_version_code(
    strategy_id: str,
    version_id: str,
    request: Request,
    service: StrategyService = Depends(get_strategy_service),
):
    """获取版本代码"""
    uid = _user_id(request)
    return service.get_version_code(strategy_id, version_id, uid)


@router.delete("/{strategy_id}/versions/{version_id}")
@require_perm_async("quant-analysis:strategy:version")
async def delete_version(
    strategy_id: str,
    version_id: str,
    request: Request,
    service: StrategyService = Depends(get_strategy_service),
):
    """删除版本"""
    uid = _user_id(request)
    return service.delete_version(strategy_id, version_id, uid)


@router.post("/{strategy_id}/versions/compare")
@require_perm_async("quant-analysis:strategy:version")
async def compare_versions(
    strategy_id: str,
    request: Request,
    body: VersionCompareRequest,
    service: StrategyService = Depends(get_strategy_service),
):
    """比较两个版本的差异"""
    uid = _user_id(request)
    return service.compare_versions(strategy_id, uid, body)
