"""
实验管道 API 路由
==================

所有接口挂载于 /api/experiment/*
认证：使用 get_current_user 依赖注入。
"""

import json
import logging
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse

from backend.src.apps import ROUTER_PREFIX
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.helpers import extract_user_id as _user_id

from ..application.dependencies import get_experiment_handler

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{ROUTER_PREFIX}/experiment", tags=["实验管道"], dependencies=[Depends(get_current_user)])


@router.post("/run")
async def run_experiment(request: Request, payload: dict = None, handler=Depends(get_experiment_handler)):
    """运行实验"""
    uid = _user_id(request)
    return await handler.run_experiment(uid, payload or {})


@router.post("/regime")
async def detect_regime(request: Request, payload: dict = None, handler=Depends(get_experiment_handler)):
    """检测市场环境"""
    uid = _user_id(request)
    return await handler.detect_regime(uid, payload or {})


@router.post("/score")
async def score_strategy(request: Request, payload: dict = None, handler=Depends(get_experiment_handler)):
    """策略评分"""
    uid = _user_id(request)
    return await handler.score_strategy(uid, payload or {})


@router.get("/list")
async def list_experiments(
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    handler=Depends(get_experiment_handler),
):
    """列出用户的实验"""
    uid = _user_id(request)
    return await handler.list_experiments(uid, limit, offset)


@router.get("/{experiment_id}")
async def get_experiment(request: Request, experiment_id: str, handler=Depends(get_experiment_handler)):
    """获取实验详情"""
    uid = _user_id(request)
    return await handler.get_experiment(uid, experiment_id)


@router.delete("/{experiment_id}")
async def delete_experiment(request: Request, experiment_id: str, handler=Depends(get_experiment_handler)):
    """删除实验"""
    uid = _user_id(request)
    return await handler.delete_experiment(uid, experiment_id)


@router.post("/ai-pipeline")
async def run_ai_pipeline(request: Request, payload: dict = None, handler=Depends(get_experiment_handler)):
    """启动 AI 驱动的多轮策略优化 Pipeline。

    请求体:
        - strategy_description: 策略描述（字符串）
        - optimization_target: 优化目标指标，默认 "sharpe_ratio"
        - max_rounds: 最大优化轮数，默认取配置 AI_PIPELINE_MAX_ROUNDS
        - early_stop_score: 提前停止分数阈值，默认取配置 AI_PIPELINE_EARLY_STOP_SCORE
        - parameter_space: 参数空间定义
        - base: 基础策略配置（同 /run 接口）
        - stream: 是否使用 SSE 流式返回进度（默认 False）

    当 stream=True 时，返回 SSE 事件流，每个事件包含当前轮次的进度信息，
    最后一个事件包含完整结果。
    """
    uid = _user_id(request)
    body = payload or {}
    use_stream = bool(body.get("stream", False))

    if not use_stream:
        return await handler.run_ai_pipeline(uid, body)

    # SSE streaming mode
    async def _sse_generator() -> Any:
        progress_events: list[dict[str, Any]] = []

        def on_progress(event: dict[str, Any]) -> None:
            progress_events.append(event)

        # L5 修复：把 SSE 主流程包在 try/except/finally 中，确保：
        #   1. 下游 consumer 中途断开（GeneratorExit / CancelledError）时，
        #      ``run_ai_pipeline_streaming`` 内的 persist（DB 写）仍会通过
        #      ``_persist_experiment_sync`` 的 finally 块关闭连接；
        #   2. 异常路径也能向 client 推送一个 ``type: error`` 事件，避免
        #      前端 EventSource 静默挂起。
        result: dict[str, Any] | None = None
        error_payload: str | None = None
        try:
            result = await handler.run_ai_pipeline_streaming(uid, body, on_progress=on_progress)
        except Exception as exc:  # noqa: BLE001
            logger.exception("AI pipeline SSE stream failed: %s", exc)
            error_payload = str(exc)
        finally:
            # 无论成功 / 失败 / 被取消，都把已积累的进度事件刷给 client。
            for event in progress_events:
                yield f"data: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"
            if error_payload is not None:
                yield (
                    f"data: {json.dumps({'type': 'error', 'error': error_payload}, ensure_ascii=False, default=str)}\n\n"
                )
            else:
                # Yield final result
                yield f"data: {json.dumps({'type': 'complete', 'result': result}, ensure_ascii=False, default=str)}\n\n"

    return StreamingResponse(
        _sse_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
