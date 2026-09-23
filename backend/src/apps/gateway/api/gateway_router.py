"""
Gateway 状态监控与交易 API 路由（重构版）
=========================================

Router 层：仅处理 HTTP 协议细节，业务逻辑委托给 GatewayService。
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from backend.src.apps.trading.infrastructure.gateway_service import GatewayService, get_gateway_service
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.schemas.gateway import (
    GatewayConnectRequest,
    GatewayListResponse,
    OrderRequest,
    StopOrderRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/gateway", tags=["gateway"])
gateway_protected_router = APIRouter(
    prefix="/api/v1/gateway", tags=["gateway"], dependencies=[Depends(get_current_user)]
)


# ---------------------------------------------------------------------------
# 响应模型（Router 层定义，仅用于 OpenAPI 文档）
# ---------------------------------------------------------------------------


class ConnectResponse(BaseModel):
    gateway_key: str
    message: str
    state: str
    account_id: str | None = None


class DisconnectResponse(BaseModel):
    gateway_key: str
    message: str


class HeartbeatResponse(BaseModel):
    status: str
    timestamp: float


class DataResponse(BaseModel):
    data: Any
    error: str | None = None


# ---------------------------------------------------------------------------
# 端点定义
# ---------------------------------------------------------------------------


@router.get("/health", response_model=GatewayListResponse, summary="Gateway 健康状态列表")
def list_gateway_health(service: GatewayService = Depends(get_gateway_service)):
    """获取所有 Gateway 会话的健康状态（无需认证）。"""
    health_list = service.list_health()
    return GatewayListResponse(gateways=health_list)


@gateway_protected_router.post("/connect", response_model=ConnectResponse, summary="连接 Gateway")
def connect_gateway(
    req: GatewayConnectRequest,
    service: GatewayService = Depends(get_gateway_service),
):
    """连接指定交易所 Gateway。"""
    try:
        result = service.connect(req.model_dump())
        return ConnectResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except RuntimeError as e:
        detail = str(e)
        status_code = 503 if "引擎不可用" in detail or "engine unavailable" in detail.lower() else 400
        raise HTTPException(status_code=status_code, detail=detail) from e


@gateway_protected_router.post("/{gateway_key}/disconnect", response_model=DisconnectResponse, summary="断开 Gateway")
def disconnect_gateway(
    gateway_key: str,
    service: GatewayService = Depends(get_gateway_service),
):
    """断开指定 Gateway 连接。"""
    try:
        result = service.disconnect(gateway_key)
        return DisconnectResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


@gateway_protected_router.post("/{gateway_key}/heartbeat", response_model=HeartbeatResponse, summary="上报心跳")
def report_heartbeat(
    gateway_key: str,
    service: GatewayService = Depends(get_gateway_service),
    body: dict | None = None,
):
    """上报心跳（供内部服务调用）。"""
    try:
        result = service.heartbeat(gateway_key, body or {})
        return HeartbeatResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


@gateway_protected_router.get("/{gateway_key}/account", summary="获取账户资金")
def get_gateway_account(
    gateway_key: str,
    service: GatewayService = Depends(get_gateway_service),
):
    """获取账户资金信息。"""
    try:
        return {"data": service.get_account(gateway_key), "error": None}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@gateway_protected_router.get("/{gateway_key}/positions", summary="获取持仓")
def get_gateway_positions(
    gateway_key: str,
    service: GatewayService = Depends(get_gateway_service),
):
    """获取当前持仓。"""
    try:
        return {"data": service.get_positions(gateway_key), "error": None}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@gateway_protected_router.get("/{gateway_key}/orders", summary="获取今日委托")
def get_gateway_orders(
    gateway_key: str,
    service: GatewayService = Depends(get_gateway_service),
):
    """获取今日委托列表。"""
    try:
        return {"data": service.get_orders(gateway_key), "error": None}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@gateway_protected_router.post("/{gateway_key}/orders", summary="提交委托")
def submit_gateway_order(
    gateway_key: str,
    body: OrderRequest,
    service: GatewayService = Depends(get_gateway_service),
):
    """提交下单请求。"""
    try:
        return {
            "data": service.submit_order(gateway_key, body.model_dump()),
            "error": None,
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@gateway_protected_router.delete("/{gateway_key}/orders/{order_id}", summary="撤单")
def cancel_gateway_order(
    gateway_key: str,
    order_id: str,
    service: GatewayService = Depends(get_gateway_service),
):
    """撤销指定委托。"""
    try:
        return {"data": {"cancelled": service.cancel_order(gateway_key, order_id)}, "error": None}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@gateway_protected_router.post("/{gateway_key}/stop-loss", summary="设置止损单")
def set_gateway_stop_loss(
    gateway_key: str,
    body: StopOrderRequest,
    service: GatewayService = Depends(get_gateway_service),
):
    """设置止损条件单。"""
    try:
        return {
            "data": {"condition_id": service.set_stop_loss(gateway_key, body.model_dump())},
            "error": None,
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@gateway_protected_router.post("/{gateway_key}/stop-profit", summary="设置止盈单")
def set_gateway_stop_profit(
    gateway_key: str,
    body: StopOrderRequest,
    service: GatewayService = Depends(get_gateway_service),
):
    """设置止盈条件单。"""
    try:
        return {
            "data": {"condition_id": service.set_stop_profit(gateway_key, body.model_dump())},
            "error": None,
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@gateway_protected_router.get("/{gateway_key}/condition-orders", summary="获取条件单列表")
def get_gateway_condition_orders(
    gateway_key: str,
    symbol: str | None = Query(default=None),
    service: GatewayService = Depends(get_gateway_service),
):
    """获取条件单列表，可按 symbol 过滤。"""
    try:
        return {"data": service.get_condition_orders(gateway_key, symbol), "error": None}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@gateway_protected_router.delete("/{gateway_key}/condition-orders/{condition_id}", summary="取消条件单")
def delete_gateway_condition_order(
    gateway_key: str,
    condition_id: str,
    service: GatewayService = Depends(get_gateway_service),
):
    """取消指定条件单。"""
    try:
        return {"data": {"cancelled": service.cancel_condition_order(gateway_key, condition_id)}, "error": None}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@gateway_protected_router.get("/{gateway_key}/risk-params", summary="获取风控参数")
def get_gateway_risk_params(
    gateway_key: str,
    service: GatewayService = Depends(get_gateway_service),
):
    """获取当前风控参数（含日累计盈亏）。"""
    try:
        return {"data": service.get_risk_params(gateway_key), "error": None}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@gateway_protected_router.post("/{gateway_key}/risk-params", summary="更新风控参数")
def update_gateway_risk_params(
    gateway_key: str,
    body: dict,
    service: GatewayService = Depends(get_gateway_service),
):
    """更新风控参数。"""
    try:
        service.set_risk_params(gateway_key, body)
        return {"data": None, "error": None, "message": "风控参数已更新"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
