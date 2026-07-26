"""
Market Insight WebSocket 路由 — 独立 Router，不受 HTTP 路由级 dependencies 影响。

将 WebSocket 端点从 market_insight_router 中拆出，
避免 FastAPI 将路由级 Depends(get_current_user) 注入 WebSocket，
导致 HTTPBearer.__call__() 缺少 request 参数。
"""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)

router = APIRouter(tags=["market-insight-ws"])

# 延迟导入，避免循环依赖
from backend.core.auth import extract_ws_bearer_token, validate_websocket_token_or_raise  # noqa: E402


@router.websocket("/api/v1/market-insight/ws/training-progress")
async def ws_training_progress(websocket: WebSocket):
    """WebSocket 端点：实时推送训练进度，替代 HTTP 轮询。

    连接后每 2 秒推送一次进度，客户端断开时自动清理。
    认证通过 WebSocket subprotocol 中的 Bearer token。
    """
    user_id = None
    try:
        token = extract_ws_bearer_token(websocket)
        if not token:
            await websocket.accept()
            await websocket.close(code=4001, reason="Missing bearer token")
            return
        if not await validate_websocket_token_or_raise(websocket, token):
            await websocket.accept()
            await websocket.close(code=4001, reason="Invalid token")
            return
        await websocket.accept()

        from backend.src.apps.market_data.infrastructure.market_insight_service import get_market_insight_service

        service = get_market_insight_service()
        since_id = 0

        while True:
            try:
                progress = service.get_training_progress(since_id)
                await websocket.send_json(
                    {
                        "type": "progress",
                        "data": progress,
                    }
                )
                if progress.get("new_records", 0) > 0:
                    since_id = progress.get("max_id", since_id)
                await asyncio.sleep(2)
            except WebSocketDisconnect:
                logger.info("WS training-progress: 客户端断开 since_id=%d", since_id)
                break
            except Exception:
                logger.exception("Unexpected error in market_insight_ws_router")

                logger.exception("WS training-progress 推送异常")
                try:
                    await websocket.send_json({"type": "error", "data": {"message": "进度查询异常"}})
                except Exception:
                    logger.exception("Unexpected error in market_insight_ws_router")

                    break
                await asyncio.sleep(5)
    except WebSocketDisconnect:
        logger.info("WS training-progress: 连接阶段断开")
    except Exception:
        logger.exception("Unexpected error in market_insight_ws_router")

        logger.exception("WS training-progress: 未预期的异常 user=%s", user_id)
