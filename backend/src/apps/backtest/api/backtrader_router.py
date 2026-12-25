"""
Backtrader API 路由（薄路由版 · Legacy 轨道）
=============================================
提供回测相关的 REST API 接口。
所有业务逻辑委托给 BacktestService，本文件只做 HTTP 协议转换。

分层架构:
  Model  → backend/models/backtest.py
  Service → backend/services/backtest_service.py
  Router  → 本文件

双轨制说明（见 ADR-005）：
  本文件是 Legacy 轨道（prefix=/api/backtrader），提供完整回测引擎功能。
  DDD 轨道见 backend/src/apps/backtest/api/controllers.py（prefix=/api/backtest），
  提供 CRUD 风格的回测管理。
  两者前缀不同、无冲突，Legacy 侧重批量运行/优化/SSE 流，DDD 侧重单个回测生命周期管理。
"""

import asyncio
import logging
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, ConfigDict

from backend.src.apps import ROUTER_PREFIX
from backend.src.apps.backtest.infrastructure.backtest_service import BacktestService, get_backtest_service
from backend.src.shared.common.sse import (
    SSEStreamManager,
    create_sse_stream_response,
    format_sse_event,
)
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.metrics import BACKTEST_RUN_TOTAL
from backend.src.shared.schemas.backtest import (
    BacktestHistoryRecord,
    BacktestRequest,
    BacktestResponse,
    BatchBacktestRequest,
    OptimizeBacktestRequest,
)

logger = logging.getLogger(__name__)

# ── Response Schemas ────────────────────────────────────────────────────────────


class StrategyItem(BaseModel):
    """单个策略配置项"""

    id: str
    name: str
    description: str | None = None
    params: dict | None = None


class HistoryItem(BaseModel):
    """单个回测历史记录（透传 BacktestHistory.to_frontend_dict() 的 camelCase 结构）。

    历史缺陷：此处曾要求 snake_case 必填字段 strategy_id / symbol / created_at，
    而 get_history() 返回的是 to_frontend_dict() 的 camelCase 全字段，
    response_model 校验必然 500（GET /api/backtrader/history 不可用），
    且会丢弃 totalReturn 等前端绩效页需要的指标字段。
    现仅声明稳定必填项 id，其余字段通过 extra="allow" 原样透传。
    """

    model_config = ConfigDict(extra="allow")

    id: str
    strategyName: str | None = None
    stockCode: str | None = None
    createdAt: str | None = None


class HistoryListResponse(BaseModel):
    """回测历史列表响应"""

    data: list[HistoryItem]
    total: int
    page: int
    page_size: int


class BacktestResultData(BaseModel):
    """回测执行结果数据"""

    results: list | None = None
    stats: dict | None = None


class BatchRunResponseData(BaseModel):
    """批量回测结果"""

    items: list[dict]
    total: int


class OptimizeResultData(BaseModel):
    """参数优化结果"""

    filtered_combinations: int | None = None
    tested: int | None = None
    best_params: dict | None = None
    best_result: dict | None = None


class UploadCsvData(BaseModel):
    """CSV 上传结果数据"""

    filename: str
    path: str


class CancelTaskData(BaseModel):
    """取消任务响应数据"""

    task_id: str
    cancelled: bool


class ApiResponseData(BaseModel):
    """通用 data/error/message 响应结构"""

    data: Any | None = None
    error: str | None = None
    message: str = "success"


class LibraryStrategyCodeData(BaseModel):
    """策略库策略源码响应"""

    code: str | None = None


class IndicatorData(BaseModel):
    """单个指标定义"""

    name: str
    params: list | None = None


class DeleteResultData(BaseModel):
    """删除操作结果"""

    deleted: bool


class UploadCsvResponse(BaseModel):
    """CSV上传响应"""

    data: UploadCsvData | None = None
    error: str | None = None
    message: str | None = None


class CancelResponse(BaseModel):
    """取消任务响应"""

    data: CancelTaskData
    error: str | None = None
    message: str = "success"


# 创建路由
router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/backtrader",
    tags=["Backtrader 回测"],
    dependencies=[Depends(get_current_user)],
)

# SSE 流任务管理器
_stream_manager = SSEStreamManager()


# ── 策略管理 ───────────────────────────────────────────────────────────────


@router.get("/strategies")
async def get_strategies(service: BacktestService = Depends(get_backtest_service)):
    """获取预置策略列表"""
    return service.get_strategies()


@router.get("/library-strategies")
async def get_library_strategies(
    category: str | None = None,
    keyword: str | None = None,
    service: BacktestService = Depends(get_backtest_service),
):
    """获取策略库列表"""
    return service.get_library_strategies(category=category, keyword=keyword)


# ── 回测历史 ───────────────────────────────────────────────────────────────


@router.get("/history", response_model=HistoryListResponse)
async def get_backtest_history(
    strategy_id: str | None = None,
    stock_code: str | None = None,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    service: BacktestService = Depends(get_backtest_service),
):
    result = service.get_backtest_history(
        strategy_id=strategy_id,
        stock_code=stock_code,
        limit=limit,
        offset=offset,
    )
    # service 返回 {data: {list, total, ...}, error, message}
    # HistoryListResponse 期望 {data: list, total, page, page_size}
    # 注意：items 是 to_frontend_dict() 的 camelCase 完整记录，HistoryItem
    # 通过 extra="allow" 透传，勿改回 snake_case 必填字段（会重现 500）。
    # 注意：items 是 to_frontend_dict() 的 camelCase 完整记录，HistoryItem
    # 通过 extra="allow" 透传，勿改回 snake_case 必填字段（会重现 500）。
    inner = result.get("data", {})
    if isinstance(inner, dict):
        items = inner.get("list", inner.get("data", []))
        total = inner.get("total", len(items))
    else:
        items = inner
        total = len(inner)
    return HistoryListResponse(
        data=items,
        total=total,
        page=(offset // max(limit, 1)) + 1 if limit > 0 else 1,
        page_size=limit,
    )


@router.post("/history")
async def save_backtest_history(
    record: BacktestHistoryRecord,
    service: BacktestService = Depends(get_backtest_service),
):
    return service.save_backtest_history(record)


@router.get("/library-strategies/{strategy_id}/code")
async def get_library_strategy_code(
    strategy_id: str,
    service: BacktestService = Depends(get_backtest_service),
):
    """获取策略库中单个策略的完整源码"""
    result = service.get_library_strategy_code(strategy_id)
    status = result.get("status")
    if status is not None:
        raise HTTPException(status_code=status, detail=result.get("error"))
    return result


# ── 指标列表 ───────────────────────────────────────────────────────────────


@router.get("/indicators")
async def get_indicators(service: BacktestService = Depends(get_backtest_service)):
    """获取支持的指标列表"""
    return service.get_indicators()


@router.delete("/history/{record_id}")
async def delete_backtest_history(
    record_id: str,
    service: BacktestService = Depends(get_backtest_service),
):
    return service.delete_backtest_history(record_id)


# ── 回测执行 ───────────────────────────────────────────────────────────────


def _safe_count_backtest_run(origin: str, result: str) -> None:
    # V0.3 埋点：计数失败绝不影响回测主流程（仅 debug 留痕）
    try:
        BACKTEST_RUN_TOTAL.labels(origin=origin, result=result).inc()
    except Exception:  # noqa: BLE001
        logger.debug("[Metrics] backtest run counter failed", exc_info=True)


@router.post("/run", response_model=BacktestResponse)
async def run_backtest(
    request: BacktestRequest,
    service: BacktestService = Depends(get_backtest_service),
):
    """运行回测（同步方式）"""
    try:
        payload = await asyncio.to_thread(service.execute_backtest, request)
        _safe_count_backtest_run("user", "success")
        return {"data": payload, "error": None, "message": "success"}
    except ValueError as e:
        _safe_count_backtest_run("user", "failure")
        logger.warning("[Backtrader] 参数验证失败: %s", e)
        return {"data": None, "error": str(e), "message": "参数验证失败"}
    except Exception as e:
        _safe_count_backtest_run("user", "failure")
        logger.error("[Backtrader] 回测失败: %s", e, exc_info=True)
        return {"data": None, "error": str(e), "message": "回测失败"}


@router.post("/batch-run", response_model=ApiResponseData)
async def run_batch_backtest(
    body: BatchBacktestRequest,
    service: BacktestService = Depends(get_backtest_service),
):
    """批量回测多个标的，返回按夏普排序的结果列表"""
    try:
        payload = await asyncio.to_thread(service.execute_batch_backtest, body.symbol_list, body.base_request)
        return {"data": payload, "error": None, "message": "success"}
    except ValueError as e:
        logger.warning("[Backtrader] 批量回测参数验证失败: %s", e)
        return {"data": None, "error": str(e), "message": "参数验证失败"}
    except Exception as e:
        logger.error("[Backtrader] 批量回测失败: %s", e, exc_info=True)
        return {"data": None, "error": str(e), "message": "批量回测失败"}


@router.post("/optimize", response_model=ApiResponseData)
async def optimize_backtest(
    body: OptimizeBacktestRequest,
    service: BacktestService = Depends(get_backtest_service),
):
    """网格搜索式参数优化（同步方式）"""
    try:
        payload = await asyncio.to_thread(service.execute_optimization, body)
        return {"data": payload, "error": None, "message": "success"}
    except ValueError as e:
        logger.warning("[Backtrader] 参数优化验证失败: %s", e)
        return {"data": None, "error": str(e), "message": "参数验证失败"}
    except Exception as e:
        logger.error("[Backtrader] 参数优化失败: %s", e, exc_info=True)
        return {"data": None, "error": str(e), "message": "参数优化失败"}


# ── SSE 流式端点 ───────────────────────────────────────────────────────────


@router.post("/optimize-stream")
async def optimize_backtest_stream(
    body: OptimizeBacktestRequest,
    service: BacktestService = Depends(get_backtest_service),
):
    """以 SSE 方式执行参数优化，持续推送进度与最终结果"""

    async def event_generator():
        task_id = f"opt_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
        _stream_manager.register(task_id)

        try:
            raw_combinations = 0
            try:
                from backend.src.apps.backtrader_engine.optimization_runner import build_param_combinations

                raw_combinations = len(build_param_combinations(body.param_grid))
            except Exception as _exc:
                logger.exception("Suppressed error in backtrader_router")
                raw_combinations = 0

            yield format_sse_event(
                {
                    "type": "progress",
                    "step": "received",
                    "message": "已接收参数优化请求",
                    "progress": 0,
                    "task_id": task_id,
                    "index": 0,
                    "total": raw_combinations,
                    "payload": {"tested": 0, "failed": 0, "raw_combinations": raw_combinations},
                }
            )
            _stream_manager.assert_not_cancelled(task_id)

            loop = asyncio.get_running_loop()
            progress_queue: asyncio.Queue = asyncio.Queue()

            def progress_callback(event):
                loop.call_soon_threadsafe(progress_queue.put_nowait, event)

            worker = loop.run_in_executor(
                None,
                lambda: service.execute_optimization(body, progress_callback=progress_callback),
            )

            while True:
                _stream_manager.assert_not_cancelled(task_id)
                if worker.done() and progress_queue.empty():
                    break
                try:
                    event = await asyncio.wait_for(progress_queue.get(), timeout=0.2)
                except asyncio.TimeoutError:
                    continue

                tested = int(event.get("tested") or 0)
                total = int(event.get("total") or 0)
                failed = int(event.get("failed") or 0)
                progress = int(round((tested / total) * 100)) if total > 0 else 0
                yield format_sse_event(
                    {
                        "type": "progress",
                        "step": "optimization",
                        "message": f"参数优化进行中：{tested}/{total}",
                        "progress": progress,
                        "task_id": task_id,
                        "index": tested,
                        "total": total,
                        "payload": {"tested": tested, "failed": failed},
                    }
                )

            payload = await worker
            _stream_manager.assert_not_cancelled(task_id)
            yield format_sse_event(
                {
                    "type": "result",
                    "step": "result",
                    "message": "参数优化完成",
                    "progress": 100,
                    "task_id": task_id,
                    "index": int(payload.get("tested") or 0),
                    "total": int(payload.get("filtered_combinations") or 0),
                    "result": payload,
                },
                event="result",
            )
            yield format_sse_event(
                {
                    "type": "done",
                    "step": "done",
                    "message": "参数优化流式任务已结束",
                    "progress": 100,
                    "done": True,
                    "task_id": task_id,
                },
                event="done",
            )

        except asyncio.CancelledError:
            yield format_sse_event(
                {
                    "type": "cancelled",
                    "step": "cancelled",
                    "message": "参数优化任务已取消",
                    "progress": 100,
                    "done": True,
                    "task_id": task_id,
                    "error": "参数优化任务已取消",
                },
                event="cancelled",
            )
        except Exception as e:
            logger.error("[Backtrader] 流式参数优化失败: %s", e, exc_info=True)
            yield format_sse_event(
                {
                    "type": "error",
                    "step": "exception",
                    "message": str(e),
                    "progress": 100,
                    "done": True,
                    "task_id": task_id,
                    "error": str(e),
                },
                event="error",
            )
        finally:
            _stream_manager.cleanup(task_id)

    return create_sse_stream_response(event_generator())


@router.post("/run-stream")
async def run_backtest_stream(
    request: BacktestRequest,
    service: BacktestService = Depends(get_backtest_service),
):
    """以 SSE 方式运行回测，向前端持续推送阶段进度与最终结果"""

    async def event_generator():
        task_id = f"stream_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
        cancel_event = _stream_manager.register(task_id)
        symbol = request.symbol
        total = 1
        index = 1

        try:
            yield format_sse_event(
                {
                    "type": "progress",
                    "step": "received",
                    "message": "已接收回测请求",
                    "progress": 5,
                    "task_id": task_id,
                    "symbol": symbol,
                    "index": index,
                    "total": total,
                }
            )
            _stream_manager.assert_not_cancelled(task_id)

            yield format_sse_event(
                {
                    "type": "progress",
                    "step": "prepare",
                    "message": "正在准备策略参数",
                    "progress": 15,
                    "task_id": task_id,
                    "symbol": symbol,
                    "index": index,
                    "total": total,
                }
            )
            service.collect_strategy_params(request)
            _stream_manager.assert_not_cancelled(task_id)

            yield format_sse_event(
                {
                    "type": "progress",
                    "step": "data",
                    "message": f"正在加载 {symbol} 数据",
                    "progress": 35,
                    "task_id": task_id,
                    "symbol": symbol,
                    "index": index,
                    "total": total,
                }
            )
            service.resolve_feeds(request)
            _stream_manager.assert_not_cancelled(task_id)

            yield format_sse_event(
                {
                    "type": "progress",
                    "step": "engine",
                    "message": "正在执行回测引擎",
                    "progress": 60,
                    "task_id": task_id,
                    "symbol": symbol,
                    "index": index,
                    "total": total,
                }
            )
            from backend.src.shared.common.quant_source import normalize_backtest_source

            request.data_source = normalize_backtest_source(request.data_source)
            payload = await asyncio.to_thread(service.execute_backtest, request)
            _stream_manager.assert_not_cancelled(task_id)
            result = {"data": payload, "error": None, "message": "success"}

            if result.get("error"):
                yield format_sse_event(
                    {
                        "type": "error",
                        "step": "error",
                        "message": result.get("error") or "回测失败",
                        "progress": 100,
                        "done": True,
                        "task_id": task_id,
                        "symbol": symbol,
                        "index": index,
                        "total": total,
                        "error": result.get("error") or "回测失败",
                    },
                    event="error",
                )
                return

            yield format_sse_event(
                {
                    "type": "progress",
                    "step": "finalize",
                    "message": "正在整理回测结果",
                    "progress": 90,
                    "task_id": task_id,
                    "symbol": symbol,
                    "index": index,
                    "total": total,
                }
            )
            _stream_manager.assert_not_cancelled(task_id)
            yield format_sse_event(
                {
                    "type": "result",
                    "step": "result",
                    "message": "回测完成",
                    "progress": 100,
                    "done": False,
                    "result": result.get("data"),
                    "task_id": task_id,
                    "symbol": symbol,
                    "index": index,
                    "total": total,
                },
                event="result",
            )
            yield format_sse_event(
                {
                    "type": "done",
                    "step": "done",
                    "message": "回测流式任务已结束",
                    "progress": 100,
                    "done": True,
                    "task_id": task_id,
                    "symbol": symbol,
                    "index": index,
                    "total": total,
                },
                event="done",
            )

        except asyncio.CancelledError:
            logger.info("[Backtrader] 流式回测任务已取消: %s", task_id)
            yield format_sse_event(
                {
                    "type": "cancelled",
                    "step": "cancelled",
                    "message": "回测任务已取消",
                    "progress": 100,
                    "done": True,
                    "task_id": task_id,
                    "symbol": symbol,
                    "index": index,
                    "total": total,
                    "error": "回测任务已取消",
                },
                event="cancelled",
            )
        except Exception as e:
            logger.error("[Backtrader] 流式回测失败: %s", e, exc_info=True)
            yield format_sse_event(
                {
                    "type": "error",
                    "step": "exception",
                    "message": str(e),
                    "progress": 100,
                    "done": True,
                    "task_id": task_id,
                    "symbol": symbol,
                    "index": index,
                    "total": total,
                    "error": str(e),
                },
                event="error",
            )
        finally:
            if cancel_event.is_set():
                logger.info("[Backtrader] 已清理已取消任务: %s", task_id)
            _stream_manager.cleanup(task_id)

    return create_sse_stream_response(event_generator())


@router.post("/upload-csv", response_model=ApiResponseData)
async def upload_csv_backtest_file(
    file: UploadFile = File(...),
    service: BacktestService = Depends(get_backtest_service),
):
    """上传 CSV 文件供回测使用"""
    original_filename = file.filename or "backtest.csv"
    content = await file.read(10 * 1024 * 1024 + 1)

    data, error_msg, http_status = service.upload_csv(original_filename, content)

    if error_msg is not None:
        raise HTTPException(status_code=http_status, detail=error_msg)
    return {"data": data, "error": None, "message": "success"}


@router.post("/cancel/{task_id}", response_model=ApiResponseData)
async def cancel_backtest_stream(task_id: str):
    if not _stream_manager.has_task(task_id):
        raise HTTPException(status_code=404, detail="回测任务不存在或已结束")

    cancel_event = _stream_manager.get_cancel_event(task_id)
    if cancel_event and not cancel_event.is_set():
        cancel_event.set()

    return {
        "data": {"task_id": task_id, "cancelled": True},
        "error": None,
        "message": "success",
    }
