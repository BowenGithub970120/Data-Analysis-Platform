from __future__ import annotations

import asyncio
import logging
import time

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from backend.src.bootstrap.gateway_manager import GatewayManager
from backend.src.shared.core.auth import extract_ws_bearer_token, validate_websocket_token_or_raise

logger = logging.getLogger(__name__)

router = APIRouter(tags=["gateway-ws"])


@router.websocket("/{gateway_key}")
async def gateway_websocket(websocket: WebSocket, gateway_key: str):
    token = extract_ws_bearer_token(websocket)
    try:
        validate_websocket_token_or_raise(websocket, token)
    except Exception as _exc:
        logger.exception("Suppressed error in gateway_ws")
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    # 回传客户端请求的 subprotocol（浏览器规范：客户端发 Sec-WebSocket-Protocol 时，服务端必须选一个回传）
    requested = websocket.headers.get("sec-websocket-protocol", "")
    subprotocol = None
    if requested:
        for item in requested.split(","):
            candidate = item.strip()
            if candidate.lower().startswith("bearer."):
                subprotocol = candidate
                break
    await websocket.accept(subprotocol=subprotocol)
    try:
        while True:
            session = GatewayManager.get_session(gateway_key)
            if not session:
                await websocket.send_json({"type": "error", "message": "Gateway 不存在"})
                await websocket.close()
                return

            payload = {
                "type": "snapshot",
                "gateway_key": gateway_key,
                "state": session.status,
                "connected": session.is_connected,
                "positions": [],
                "account": {},
                "orders": [],
                "ts": time.time(),
            }

            if session.is_connected:
                try:
                    payload["positions"] = GatewayManager.get_positions(gateway_key)
                    payload["account"] = GatewayManager.get_account(gateway_key)
                    payload["orders"] = GatewayManager.get_orders(gateway_key)
                except Exception as exc:
                    payload = {"type": "error", "message": str(exc), "gateway_key": gateway_key, "ts": time.time()}

            await websocket.send_json(payload)
            await asyncio.sleep(2)
    except WebSocketDisconnect:
        return
