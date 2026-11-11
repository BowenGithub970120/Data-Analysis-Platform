"""回测交易上下文 - API 控制器（SQLAlchemy 版）"""

import json
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.src.db.engine import get_db
from backend.src.db.models.strategy import Strategy as StrategyModel
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

from ..domain.entities import Backtest, BacktestStatus
from ..domain.services import BacktestService
from ..infrastructure.data_feed import get_available_data_source, get_data_feed, get_multi_data_feeds
from ..infrastructure.engine_adapter import BacktraderAdapter
from ..infrastructure.repositories import SQLAlchemyBacktestRepository
from .schemas import (
    BacktestCreate,
    BacktestListResponse,
    BacktestResponse,
)

logger = logging.getLogger(__name__)

from backend.src.apps import ROUTER_PREFIX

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


# 领域服务（单例）
_backtest_service = BacktestService()


def get_backtest_repo(db: Session = Depends(get_db)) -> SQLAlchemyBacktestRepository:
    return SQLAlchemyBacktestRepository(db=db)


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
    repo: SQLAlchemyBacktestRepository = Depends(get_backtest_repo),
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
        repo: 回测仓储（依赖注入）

    Returns:
        BacktestResponse: 创建的回测信息

    Raises:
        HTTPException: 400 如果参数无效
        HTTPException: 410 该写路径已按 ADR-057 D3 停用
    """
    _reject_ddd_write()
    backtest = _backtest_service.create_backtest(
        strategy_id=request.strategy_id,
        name=request.name,
        start_date=datetime.strptime(request.start_date, "%Y-%m-%d").date(),
        end_date=datetime.strptime(request.end_date, "%Y-%m-%d").date(),
        initial_capital=request.initial_capital,
        commission=request.commission,
    )
    backtest = repo.save(backtest)
    return _entity_to_response(backtest)


@router.get("/", response_model=BacktestListResponse, summary="获取回测列表")
async def list_backtests(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    strategy_id: int | None = Query(None),
    status: str | None = Query(None),
    repo: SQLAlchemyBacktestRepository = Depends(get_backtest_repo),
):
    """
    获取回测列表（分页）

    Args:
        page: 页码（从1开始）
        page_size: 每页数量（1-100）
        strategy_id: 按策略ID过滤（可选）
        status: 按状态过滤（可选，可选值：pending/running/completed/failed/cancelled）
        repo: 回测仓储（依赖注入）

    Returns:
        BacktestListResponse: 回测列表和分页信息

    Raises:
        HTTPException: 400 如果status值无效
    """
    status_enum = None
    if status:
        try:
            status_enum = BacktestStatus(status)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的状态: {status}") from None

    items, total = repo.list(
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
    repo: SQLAlchemyBacktestRepository = Depends(get_backtest_repo),
):
    """
    获取回测详情

    Args:
        backtest_id: 回测ID
        repo: 回测仓储（依赖注入）

    Returns:
        BacktestResponse: 回测详细信息

    Raises:
        HTTPException: 404 如果回测不存在
    """
    backtest = repo.get_by_id(backtest_id)
    if not backtest:
        raise HTTPException(status_code=404, detail="回测不存在")
    return _entity_to_response(backtest)


@router.post("/{backtest_id}/run", response_model=BacktestResponse, summary="执行回测")
@require_perm_async("backtest:backtest:run")
async def run_backtest(
    backtest_id: int,
    repo: SQLAlchemyBacktestRepository = Depends(get_backtest_repo),
    db: Session = Depends(get_db),
):
    """
    执行回测（调用 BacktraderAdapter + 真实数据源）

    Args:
        backtest_id: 回测ID
        repo: 回测仓储（依赖注入）
        db: 数据库会话（用于获取策略配置）

    Returns:
        BacktestResponse: 执行后的回测信息（包含回测结果）

    Raises:
        HTTPException: 404 如果回测不存在
        HTTPException: 400 如果回测正在执行中
        ValueError: 如果策略未配置股票代码或无法获取数据源
        HTTPException: 410 该写路径已按 ADR-057 D3 停用
    """
    _reject_ddd_write()
    backtest = repo.get_by_id(backtest_id)
    if not backtest:
        raise HTTPException(status_code=404, detail="回测不存在")
    if backtest.status == BacktestStatus.RUNNING:
        raise HTTPException(status_code=400, detail="回测正在执行中")

    # 标记开始
    _backtest_service.start_backtest(backtest)
    repo.save(backtest)

    try:
        # 使用数据适配器获取历史数据
        data_source = get_available_data_source()
        logger.info(f"[Backtest] 使用数据源: {data_source}")

        # 从策略配置中获取股票代码列表
        symbols = _get_symbols_from_strategy(backtest.strategy_id, db)
        if not symbols:
            raise ValueError(f"策略 {backtest.strategy_id} 未配置股票代码")

        logger.info(f"[Backtest] 股票代码: {symbols}")

        # 根据股票数量选择数据源
        if len(symbols) == 1:
            # 单个股票：使用普通数据源
            data_feed = get_data_feed(
                symbol=symbols[0],
                start_date=backtest.start_date.isoformat(),
                end_date=backtest.end_date.isoformat(),
                asset_type="stock",
            )
            if data_feed is None:
                raise ValueError(f"无法获取数据源: {symbols[0]}")
            data_feeds = [(symbols[0], data_feed)]
        else:
            # 多个股票：使用多数据源
            data_feeds = get_multi_data_feeds(
                symbols=symbols,
                start_date=backtest.start_date.isoformat(),
                end_date=backtest.end_date.isoformat(),
            )
            if not data_feeds:
                raise ValueError(f"无法获取数据源: {symbols}")

        # 创建引擎适配器并执行回测
        adapter = BacktraderAdapter(
            initial_capital=backtest.initial_capital,
            commission=backtest.commission,
        )
        for symbol, feed in data_feeds:
            adapter.add_data(feed, name=symbol)

        # 从策略配置中加载策略类
        strategy_class, strategy_params = _get_strategy_class(backtest.strategy_id, db)
        if strategy_class:
            adapter.add_strategy(strategy_class, **strategy_params)
            logger.info(f"[Backtest] 使用策略类: {strategy_class.__name__}, 参数: {strategy_params}")
        else:
            logger.warning("[Backtest] 未配置策略类，仅运行数据馈送")

        result = adapter.run()
        _backtest_service.complete_backtest(backtest, result)

    except Exception as e:
        logger.error(f"[Backtest] 回测执行失败 [{backtest_id}]: {e}")
        _backtest_service.fail_backtest(backtest, str(e))

    repo.save(backtest)
    return _entity_to_response(backtest)


@router.post("/{backtest_id}/cancel", response_model=BacktestResponse, summary="取消回测")
@require_perm_async("backtest:backtest:cancel")
async def cancel_backtest(
    backtest_id: int,
    repo: SQLAlchemyBacktestRepository = Depends(get_backtest_repo),
):
    """
    取消回测

    Args:
        backtest_id: 回测ID
        repo: 回测仓储（依赖注入）

    Returns:
        BacktestResponse: 取消后的回测信息

    Raises:
        HTTPException: 404 如果回测不存在
        HTTPException: 410 该写路径已按 ADR-057 D3 停用
    """
    _reject_ddd_write()
    backtest = repo.get_by_id(backtest_id)
    if not backtest:
        raise HTTPException(status_code=404, detail="回测不存在")
    backtest.cancel()
    repo.save(backtest)
    return _entity_to_response(backtest)


@router.delete("/{backtest_id}", summary="删除回测")
@require_perm_async("backtest:backtest:delete")
async def delete_backtest(
    backtest_id: int,
    repo: SQLAlchemyBacktestRepository = Depends(get_backtest_repo),
):
    """
    删除回测

    Args:
        backtest_id: 回测ID
        repo: 回测仓储（依赖注入）

    Returns:
        dict: 删除结果消息

    Raises:
        HTTPException: 404 如果回测不存在
        HTTPException: 410 该写路径已按 ADR-057 D3 停用
    """
    _reject_ddd_write()
    if not repo.delete(backtest_id):
        raise HTTPException(status_code=404, detail="回测不存在")
    return {"success": True, "message": "删除成功"}


def _get_symbols_from_strategy(strategy_id: int, db: Session) -> list[str]:
    """
    从策略配置中获取股票代码列表

    Args:
        strategy_id: 策略ID
        db: 数据库会话

    Returns:
        股票代码列表，如果未配置则返回空列表
    """
    strategy = db.query(StrategyModel).filter(StrategyModel.id == str(strategy_id)).first()
    if not strategy:
        logger.warning(f"[Backtest] 策略不存在: {strategy_id}")
        return []

    # 解析 params 字段（JSON 字符串）
    try:
        params = json.loads(strategy.params) if strategy.params else {}
    except json.JSONDecodeError:
        logger.warning(f"[Backtest] 策略 {strategy_id} 的 params 格式错误")
        return []

    # 从 params 中获取 symbols 列表
    symbols = params.get("symbols", [])
    if not symbols:
        # 如果 params 中没有，尝试从 code 字段解析（兼容旧格式）
        logger.info(f"[Backtest] 策略 {strategy_id} 未配置 symbols，使用默认代码")
        symbols = ["000001.SZ"]  # 默认股票代码

    return symbols


def _get_strategy_class(strategy_id: int, db: Session) -> tuple[type, dict]:
    """
    从策略配置中加载 Backtrader 策略类和参数（统一真源：quant_strategies DB）

    Args:
        strategy_id: 策略ID（数据库行的 id 字段，如 "002_dual_ma"）
        db: 数据库会话

    Returns:
        (策略类, 策略参数) 元组

    Raises:
        ValueError: 策略不存在于 DB 或缺少 code 字段
    """
    # 策略统一真源：所有策略都必须在 quant_strategies 表，不回退磁盘 library
    strategy = db.query(StrategyModel).filter(StrategyModel.id == str(strategy_id)).first()
    if not strategy:
        raise ValueError(
            f"策略 '{strategy_id}' 不存在于 quant_strategies 表。"
            f"请确认 id 正确，或运行 import_library_strategies.py 同步预置策略。"
        )

    # 解析 params 字段
    try:
        params = json.loads(strategy.params) if strategy.params else {}
    except json.JSONDecodeError:
        params = {}

    owner_scope = getattr(strategy, "owner_scope", "user") or "user"
    strategy_class = _import_strategy_class(None, strategy.code, owner_scope=owner_scope)
    if strategy_class is None:
        raise ValueError(
            f"策略 '{strategy_id}' 无法从 DB code 动态编译（owner_scope={owner_scope}）。"
            f"请检查策略代码是否为空或存在语法错误。"
        )
    strategy_params = params.get("strategy_params", {}) if isinstance(params, dict) else {}
    return strategy_class, strategy_params


def _import_strategy_class(class_name: str, strategy_code: str, owner_scope: str = "user") -> type | None:
    """
    动态编译策略类。

    统一真源：code 来自 DB quant_strategies 表，不再走磁盘 importlib 路径。
    owner_scope='system' 豁免 AST 沙箱（trusted=True），用户策略走受限路径。

    Returns:
        策略类或 None
    """
    if not strategy_code or not strategy_code.strip():
        return None

    try:
        from backend.src.apps.backtrader_engine.user_strategy_loader import (
            UserStrategyValidationError,
            compile_user_strategy,
        )

        trusted = owner_scope == "system"
        try:
            normalized_class, _ = compile_user_strategy(strategy_code, trusted=trusted)
        except UserStrategyValidationError as sandbox_err:
            logger.warning(f"[Backtest] 策略代码未通过 AST 沙箱校验: {sandbox_err}")
            return None
        return normalized_class
    except Exception as e:
        logger.error(f"[Backtest] 动态编译策略失败: {e}")
        return None
