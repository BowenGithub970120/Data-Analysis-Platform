"""回测交易上下文 - API 控制器（SQLAlchemy 版）"""

import json
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.core.auth import get_current_user
from backend.core.permissions import require_perm_async
from backend.db.engine import get_db
from backend.db.models.strategy import Strategy as StrategyModel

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
    """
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
    """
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
    """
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
    """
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
    从策略配置中加载 Backtrader 策略类和参数

    Args:
        strategy_id: 策略ID
        db: 数据库会话

    Returns:
        (策略类, 策略参数) 元组，如果失败则使用默认策略
    """
    # 默认策略（DualMA）
    default_class = None
    default_params = {}

    try:
        # 动态导入默认策略（使用 importlib 处理数字开头的模块名）
        import importlib

        module = importlib.import_module(
            "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.002_dual_ma.strategy_dual_ma"
        )
        default_class = module.StrategyDualMA
    except (ImportError, AttributeError) as e:
        logger.warning(f"[Backtest] 无法导入默认策略: {e}")
        return None, {}

    strategy = db.query(StrategyModel).filter(StrategyModel.id == str(strategy_id)).first()
    if not strategy:
        logger.warning(f"[Backtest] 策略不存在: {strategy_id}，使用默认策略")
        return default_class, default_params

    # 解析 params 字段
    try:
        params = json.loads(strategy.params) if strategy.params else {}
    except json.JSONDecodeError:
        logger.warning(f"[Backtest] 策略 {strategy_id} 的 params 格式错误，使用默认策略")
        return default_class, default_params

    # 获取策略类名和参数
    strategy_class_name = params.get("strategy_class", "StrategyDualMA")
    strategy_params = params.get("strategy_params", {})

    # 尝试动态导入策略类
    strategy_class = _import_strategy_class(strategy_class_name, strategy.code)
    if strategy_class is None:
        logger.warning(f"[Backtest] 无法导入策略类 {strategy_class_name}，使用默认策略")
        return default_class, strategy_params

    return strategy_class, strategy_params


def _import_strategy_class(class_name: str, strategy_code: str) -> type | None:
    """
    动态导入策略类

    Args:
        class_name: 策略类名
        strategy_code: 策略代码（可选，用于动态编译）

    Returns:
        策略类或 None
    """
    # 从 params 中获取模块路径（如果存在）
    # 格式: "module_path": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.002_dual_ma.strategy_dual_ma"
    # 这里需要从调用处传入 module_path，或者从 strategy_code 中解析

    # 优先从 backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library 中导入已知策略
    # 优先从 backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library 中导入已知策略
    known_strategies = {
        "StrategyDualMA": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.002_dual_ma.strategy_dual_ma",
        "StrategyATRBreakout": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.000_premium_rate.strategy_premium_rate",
        "StrategySimpleMAMultiData": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.003_simple_ma_multi_data.strategy_simple_ma_multi_data",
        "StrategyStopOrder": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.004_stop_order.strategy_stop_order",
        "StrategyMACDEMAFase": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.005_macd_ema_fase.strategy_macd_ema_fase",
        "StrategyMACDEMATrue": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.006_macd_ema_true.strategy_macd_ema_true",
        "StrategyKelter": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.007_kelter.strategy_kelter",
        "StrategyDualThrust": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.008_dual_thrust.strategy_dual_thrust",
        "StrategySkyGarden": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.010_sky_garden.strategy_sky_garden",
        "StrategyAbberation": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.011_abberation.strategy_abberation",
        "StrategyFei": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.012_fei.strategy_fei",
        "StrategyHanse123": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.013_hanse123.strategy_hanse123",
        "TurtleStrategy": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.033_turtle.strategy_turtle",
        "StrategyBollingerBands": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.067_bollinger_bands.strategy_bollinger_bands",
        "StrategySimpleRSI": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.072_simple_rsi.strategy_simple_rsi",
        "StrategyMACDGradient": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.073_macd_gradient.strategy_macd_gradient",
        "StrategySupertrend": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.080_supertrend.strategy_supertrend",
        "StrategyAlligator": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.081_alligator.strategy_alligator",
        "MultiDataStrategy": "backend.src.apps.backtest.infrastructure.backtrader_engine.strategies.library.058_multidata_strategy.strategy_multidata",
    }

    if class_name in known_strategies:
        try:
            import importlib

            module = importlib.import_module(known_strategies[class_name])
            return getattr(module, class_name)
        except (ImportError, AttributeError) as e:
            logger.warning(f"[Backtest] 导入已知策略失败 {class_name}: {e}")

    # 如果失败，尝试从 strategy_code 动态编译
    # 安全：复用 backtrader_engine 的 AST 沙箱（与 user_strategy_loader 同一套）
    if strategy_code and strategy_code.strip():
        try:
            from backend.src.apps.backtest.infrastructure.backtrader_engine.user_strategy_loader import (
                UserStrategyValidationError,
                compile_user_strategy,
            )

            # 复用 AST 沙箱：禁止 os/subprocess/socket/exec/eval/__import__ 等危险调用
            # compile_user_strategy 内部完成 AST 校验 + 模块注入 + 类查找
            try:
                normalized_class, _ = compile_user_strategy(strategy_code)
            except UserStrategyValidationError as sandbox_err:
                logger.warning(f"[Backtest] 策略代码未通过 AST 沙箱校验: {sandbox_err}")
                return None
            return normalized_class
        except Exception as e:
            logger.error(f"[Backtest] 动态编译策略失败: {e}")

    return None
