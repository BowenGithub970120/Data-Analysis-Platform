"""
paper_trade_router.py
=====================
模拟交易 REST API 路由（薄层编排）。

业务逻辑全部在 backend.src.apps.trading.infrastructure.paper_trade_service。
本文件仅负责：参数校验 → 调 Service → 返回结果。
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from backend.src.apps.trading.infrastructure import paper_trade_service as svc
from backend.src.shared.core.audit import audit_from_request
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.helpers import extract_user_id as _user_id

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/paper", tags=["模拟交易"], dependencies=[Depends(get_current_user)])

# 重新导出 init_paper_trade_db 供 main.py 调用
init_paper_trade_db = svc.init_paper_trade_db


# ── Pydantic schemas ──────────────────────────────────────────────────────


class CreateAccountRequest(BaseModel):
    name: str = Field("模拟账户", max_length=100)
    initial_cash: float = Field(100000, gt=0)
    strategy_id: str | None = None
    strategy_name: str | None = None
    strategy_code: str | None = None
    strategy_params: dict = Field(default_factory=dict)


class SubmitOrderRequest(BaseModel):
    account_id: str
    symbol: str
    side: str = "buy"
    order_type: str = "market"
    quantity: float = Field(..., gt=0)
    price: float | None = None
    stop_price: float | None = None
    current_price: float | None = Field(None, gt=0)
    # 业务幂等号：同一账户内唯一，重复提交返回既有订单（防网络重试双下单）
    biz_req_no: str | None = Field(None, max_length=64)


class UpdatePriceRequest(BaseModel):
    account_id: str
    prices: dict[str, float]


# ── CRUD 端点 ─────────────────────────────────────────────────────────────


@router.get("/accounts")
async def list_accounts(request: Request):
    uid = _user_id(request)
    return {"data": svc.list_accounts(uid)}


@router.post("/accounts")
async def create_account(request: Request, body: CreateAccountRequest):
    uid = _user_id(request)
    try:
        result = {
            "data": svc.create_account(
                user_id=uid,
                name=body.name,
                initial_cash=body.initial_cash,
                strategy_id=body.strategy_id,
                strategy_name=body.strategy_name,
                strategy_code=body.strategy_code,
                strategy_params=body.strategy_params,
            )
        }
        audit_from_request(request, action="paper.account.create", resource=f"user={uid}", result="created")
        return result
    except ValueError as e:
        raise HTTPException(400, str(e))  # noqa: B904


@router.delete("/accounts/{account_id}")
async def delete_account(account_id: str, request: Request):
    uid = _user_id(request)
    try:
        return {"data": svc.delete_account(uid, account_id)}
    except ValueError as e:
        raise HTTPException(404, str(e))  # noqa: B904


@router.post("/orders")
async def submit_order(request: Request, body: SubmitOrderRequest):
    uid = _user_id(request)
    try:
        result = svc.submit_order(
            user_id=uid,
            account_id=body.account_id,
            symbol=body.symbol,
            side=body.side,
            order_type=body.order_type,
            quantity=body.quantity,
            price=body.price,
            stop_price=body.stop_price,
            current_price=body.current_price,
            biz_req_no=body.biz_req_no,
        )
        audit_from_request(
            request,
            action="paper.order.submit",
            resource=f"account={body.account_id} symbol={body.symbol} side={body.side} qty={body.quantity} biz_req_no={body.biz_req_no}",
            result="replayed"
            if result.get("biz_req_no") and result.get("id") != result.get("biz_req_no")
            else "created",
        )
        return {"data": result}
    except ValueError as e:
        audit_from_request(
            request,
            action="paper.order.submit",
            resource=f"account={body.account_id} symbol={body.symbol}",
            result="failed",
            detail={"reason": str(e)[:200]},
        )
        raise HTTPException(400, str(e))  # noqa: B904


@router.get("/accounts/{account_id}")
async def get_account(account_id: str, request: Request):
    uid = _user_id(request)
    try:
        return {"data": svc.get_account_detail(uid, account_id)}
    except ValueError as e:
        raise HTTPException(404, str(e))  # noqa: B904


@router.get("/orders")
async def list_orders(request: Request, account_id: str, status: str | None = None):
    uid = _user_id(request)
    try:
        return {"data": svc.list_orders(uid, account_id, status)}
    except ValueError as e:
        raise HTTPException(404, str(e))  # noqa: B904


@router.post("/prices")
async def update_prices(request: Request, body: UpdatePriceRequest):
    uid = _user_id(request)
    try:
        return {"data": svc.update_prices(uid, body.account_id, body.prices)}
    except ValueError as e:
        raise HTTPException(404, str(e))  # noqa: B904


@router.delete("/orders/{order_id}")
async def cancel_order(order_id: str, request: Request, account_id: str):
    uid = _user_id(request)
    try:
        result = {"data": svc.cancel_order(uid, account_id, order_id)}
        audit_from_request(request, action="paper.order.cancel", resource=f"order={order_id} account={account_id}")
        return result
    except ValueError as e:
        raise HTTPException(404, str(e))  # noqa: B904


@router.get("/positions")
async def get_positions(request: Request, account_id: str):
    uid = _user_id(request)
    try:
        return {"data": svc.get_positions(uid, account_id)}
    except ValueError as e:
        raise HTTPException(404, str(e))  # noqa: B904


@router.get("/accounts/{account_id}/analysis")
async def get_account_analysis(account_id: str, request: Request):
    uid = _user_id(request)
    try:
        return {"data": svc.get_account_analysis(uid, account_id)}
    except ValueError as e:
        raise HTTPException(404, str(e))  # noqa: B904


@router.get("/accounts/{account_id}/monthly-returns")
async def get_monthly_returns(account_id: str, request: Request):
    uid = _user_id(request)
    try:
        return {"data": svc.get_monthly_returns(uid, account_id)}
    except ValueError as e:
        raise HTTPException(404, str(e))  # noqa: B904
