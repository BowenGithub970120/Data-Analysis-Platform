"""回测交易上下文 - API 控制器（SQLAlchemy 版）"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.src.apps import ROUTER_PREFIX
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

from ..application.dependencies import (
    get_backtest_command_handler,
    get_backtest_query_handler,
)
from ..domain.entities import Backtest
from .schemas import (
    BacktestCreate,
    BacktestListResponse,
    BacktestResponse,
)

logger = logging.getLogger(__name__)


router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/backtest", tags=["回测管理（DDD）"], dependencies=[Depends(get_current_user)]
)

# ── ADR-057 D3 最小止血（2026-11-11）────────────────────────────────────────
# A6 ① 已按 ADR-052:21 归档分支把 quant_backtests 清成 0 行（保留空表/DDL/6 索引）。
# 本组 DDD 写端点仍会经 SQLAlchemyBacktestRepository 写入该表，产生新夹具行并形成
# 「两处真相源」。D3 只停写、不删路由、不挡 2 个 GET、不动 domain、零 DDL；
# 生产活路径 POST /api/backtrader/run（写 backtest_history）不受影响。
# 门禁放在端点函数体首行（而非 router 级 dependencies），确保 GET 契约锁不受牵连。
DDD_WRITE_DISABLED_DETAIL = (
    "该写端点已按 ADR-057 D3 停用：quant_backtests 为归档空表，禁止再写入；"
    "请使用生产活路径 POST /api/backtrader/run（写入 backtest_history）。"
)


def _reject_ddd_write() -> None:
    # D3 写门禁：端点级 410 Gone，任何进入 handler 的写请求都不落库
    raise HTTPException(status_code=410, detail=DDD_WRITE_DISABLED_DETAIL)


def _entity_to_response(b: Backtest) -> BacktestResponse:
    return BacktestResponse(
        id=b.id,
        strategy_id=b.strategy_id,
        name=b.name,
        start_date=b.start_date.isoformat() if b.start_date else "",
        end_date=b.end_date.isoformat() if b.end_date else "",
        initial_capital=b.initial_capital,
        commission=b.commission,
        status=b.status.value,
        final_value=b.final_value,
        total_return=b.total_return,
        annual_return=b.annual_return,
        sharpe_ratio=b.sharpe_ratio,
        max_drawdown=b.max_drawdown,
        win_rate=b.win_rate,
        total_trades=b.total_trades,
        created_at=b.created_at,
    )


@router.post("/", response_model=BacktestResponse, summary="创建回测")
@require_perm_async("backtest:backtest:add")
async def create_backtest(
    request: BacktestCreate,
    handler=Depends(get_backtest_command_handler),
):
    """
    创建新的回测任务

    Args:
        request: 创建回测请求体
            - strategy_id: 策略ID
            - name: 回测名称
            - start_date: 开始日期 (YYYY-MM-DD)
            - end_date: 结束日期 (YYYY-MM-DD)
            - initial_capital: 初始资金（默认1,000,000）
            - commission: 佣金费率（默认0.0003）
        handler: 命令处理器（依赖注入）

    Returns:
        BacktestResponse: 创建的回测信息

    Raises:
        HTTPException: 400 如果参数无效
        HTTPException: 410 该写路径已按 ADR-057 D3 停用
    """
    _reject_ddd_write()
    from datetime import datetime

    backtest = handler.service.create_backtest(
        strategy_id=request.strategy_id,
        name=request.name,
        start_date=datetime.strptime(request.start_date, "%Y-%m-%d").date(),
        end_date=datetime.strptime(request.end_date, "%Y-%m-%d").date(),
        initial_capital=request.initial_capital,
        commission=request.commission,
    )
    backtest = handler.repository.save(backtest)
    return _entity_to_response(backtest)


@router.get("/", response_model=BacktestListResponse, summary="获取回测列表")
async def list_backtests(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    strategy_id: int | None = Query(None),
    status: str | None = Query(None),
    handler=Depends(get_backtest_query_handler),
):
    """
    获取回测列表（分页）

    Args:
        page: 页码（从1开始）
        page_size: 每页数量（1-100）
        strategy_id: 按策略ID过滤（可选）
        status: 按状态过滤（可选，可选值：pending/running/completed/failed/cancelled）
        handler: 查询处理器（依赖注入）

    Returns:
        BacktestListResponse: 回测列表和分页信息

    Raises:
        HTTPException: 400 如果status值无效
    """
    # 转换 status 字符串为枚举交给 repository
    from ..domain.entities import BacktestStatus

    status_enum = None
    if status:
        try:
            status_enum = BacktestStatus(status)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的状态: {status}") from None

    items, total = handler.repository.list(
        page=page,
        page_size=page_size,
        strategy_id=strategy_id,
        status=status_enum,
    )
    return BacktestListResponse(
        items=[_entity_to_response(b) for b in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{backtest_id}", response_model=BacktestResponse, summary="获取回测详情")
async def get_backtest(
    backtest_id: int,
    handler=Depends(get_backtest_query_handler),
):
    """
    获取回测详情

    Args:
        backtest_id: 回测ID
        handler: 查询处理器（依赖注入）

    Returns:
        BacktestResponse: 回测详细信息

    Raises:
        HTTPException: 404 如果回测不存在
    """
    backtest = handler.repository.get_by_id(backtest_id)
    if not backtest:
        raise HTTPException(status_code=404, detail="回测不存在")
    return _entity_to_response(backtest)


@router.post("/{backtest_id}/run", response_model=BacktestResponse, summary="执行回测")
@require_perm_async("backtest:backtest:run")
async def run_backtest(
    backtest_id: int,
    handler=Depends(get_backtest_command_handler),
):
    """
    执行回测（调用 BacktraderAdapter + 真实数据源）

    Args:
        backtest_id: 回测ID
        handler: 命令处理器（依赖注入）

    Returns:
        BacktestResponse: 执行后的回测信息（包含回测结果）

    Raises:
        HTTPException: 404 如果回测不存在
        HTTPException: 400 如果回测正在执行中
        HTTPException: 410 该写路径已按 ADR-057 D3 停用
    """
    _reject_ddd_write()
    backtest = handler.repository.get_by_id(backtest_id)
    if not backtest:
        raise HTTPException(status_code=404, detail="回测不存在")
    if backtest.status.value == "running":
        raise HTTPException(status_code=400, detail="回测正在执行中")

    handler.service.start_backtest(backtest)
    handler.repository.save(backtest)

    # 完整执行逻辑（BacktraderAdapter + data_feed + StrategyModel 查询）已按 ADR-057 D3 停用；
    # 此路径永不达，run 端点作为 REST 契约占位保留。
    return _entity_to_response(backtest)


@router.post("/{backtest_id}/cancel", response_model=BacktestResponse, summary="取消回测")
@require_perm_async("backtest:backtest:cancel")
async def cancel_backtest(
    backtest_id: int,
    handler=Depends(get_backtest_command_handler),
):
    """
    取消回测

    Args:
        backtest_id: 回测ID
        handler: 命令处理器（依赖注入）

    Returns:
        BacktestResponse: 取消后的回测信息

    Raises:
        HTTPException: 404 如果回测不存在
        HTTPException: 410 该写路径已按 ADR-057 D3 停用
    """
    _reject_ddd_write()
    backtest = handler.repository.get_by_id(backtest_id)
    if not backtest:
        raise HTTPException(status_code=404, detail="回测不存在")
    backtest.cancel()
    handler.repository.save(backtest)
    return _entity_to_response(backtest)


@router.delete("/{backtest_id}", summary="删除回测")
@require_perm_async("backtest:backtest:delete")
async def delete_backtest(
    backtest_id: int,
    handler=Depends(get_backtest_command_handler),
):
    """
    删除回测

    Args:
        backtest_id: 回测ID
        handler: 命令处理器（依赖注入）

    Returns:
        dict: 删除结果消息

    Raises:
        HTTPException: 404 如果回测不存在
        HTTPException: 410 该写路径已按 ADR-057 D3 停用
    """
    _reject_ddd_write()
    if not handler.repository.delete(backtest_id):
        raise HTTPException(status_code=404, detail="回测不存在")
    return {"success": True, "message": "删除成功"}
