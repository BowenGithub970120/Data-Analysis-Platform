"""
交易所 API 路由
================

所有接口挂载于 /api/v1/exchange/*
认证：使用 get_current_user 依赖注入。
"""

import logging

from fastapi import APIRouter, Depends, Request

from backend.src.apps.trading.infrastructure.exchange_service import ExchangeService
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.helpers import extract_user_id as _user_id

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/exchange", tags=["交易所"], dependencies=[Depends(get_current_user)])

_svc = ExchangeService()


@router.post("/accounts")
async def add_account(request: Request, payload: dict = None):
    """添加交易所账户"""
    uid = _user_id(request)
    return await _svc.add_account(uid, payload or {})


@router.get("/accounts")
async def list_accounts(request: Request):
    """列出用户的交易所账户"""
    uid = _user_id(request)
    return await _svc.list_accounts(uid)


@router.delete("/accounts/{account_id}")
async def delete_account(request: Request, account_id: str):
    """删除交易所账户"""
    uid = _user_id(request)
    return await _svc.delete_account(uid, account_id)


@router.post("/accounts/{account_id}/test")
async def test_connection(request: Request, account_id: str):
    """测试交易所连接"""
    uid = _user_id(request)
    return await _svc.test_connection(uid, account_id)


@router.post("/test-connection")
async def test_connection_payload(request: Request, payload: dict = None):
    """通过 payload 测试交易所连接"""
    uid = _user_id(request)
    account_id = str((payload or {}).get("account_id") or "")
    if account_id:
        return await _svc.test_connection(uid, account_id)
    return {"code": 1, "data": None, "message": "account_id required"}


@router.post("/order")
async def place_order(request: Request, payload: dict = None):
    """下单"""
    uid = _user_id(request)
    return await _svc.place_order(uid, payload or {})


@router.get("/positions/{account_id}")
async def get_positions(request: Request, account_id: str):
    """获取持仓"""
    uid = _user_id(request)
    return await _svc.get_positions(uid, account_id)
