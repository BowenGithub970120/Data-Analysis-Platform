"""
交易所 API 路由
================

所有接口挂载于 /api/v1/exchange/*
认证：使用 get_current_user 依赖注入。

架构：API → Application(Command/Query Handler) → Infrastructure
本文件仅负责：参数解析 → 构造 Command/Query → 调用 Handler → 返回响应
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request

from backend.src.apps import ROUTER_PREFIX
from backend.src.apps.trading.domain.errors import (
    AccountNotFoundError,
    ExchangeExecutionError,
    OrderRejectedError,
    OrderRequestError,
)
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.helpers import extract_user_id as _user_id

from ..application.command_handlers import ExchangeCommandHandler
from ..application.commands import (
    AddExchangeAccountCommand,
    DeleteExchangeAccountCommand,
    PlaceExchangeOrderCommand,
    TestExchangeConnectionCommand,
)
from ..application.queries import GetExchangePositionsQuery, ListExchangeAccountsQuery
from ..application.query_handlers import ExchangeQueryHandler

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{ROUTER_PREFIX}/exchange", tags=["交易所"], dependencies=[Depends(get_current_user)])


def _get_exchange_handlers() -> tuple[ExchangeCommandHandler, ExchangeQueryHandler]:
    """构造交易所命令/查询处理器"""
    cmd_handler = ExchangeCommandHandler()
    query_handler = ExchangeQueryHandler()
    return cmd_handler, query_handler


@router.post("/accounts")
async def add_account(request: Request, payload: dict = None):
    """添加交易所账户"""
    uid = _user_id(request)
    cmd_handler, _ = _get_exchange_handlers()

    payload = payload or {}
    cmd = AddExchangeAccountCommand(
        user_id=uid,
        exchange_id=str(payload.get("exchange_id") or "").strip(),
        api_key=str(payload.get("api_key") or "").strip(),
        secret=str(payload.get("secret") or "").strip(),
        passphrase=str(payload.get("passphrase") or "").strip(),
        label=str(payload.get("label") or ""),
        # 默认测试网：只有显式 is_testnet=False 才建实盘账户（ADR-056 决策 1）
        is_testnet=bool(payload.get("is_testnet", True)),
        config_json=str(payload.get("config_json") or "{}"),
    )
    return await cmd_handler.handle_add_account(cmd)


@router.get("/accounts")
async def list_accounts(request: Request):
    """列出用户的交易所账户"""
    uid = _user_id(request)
    _, query_handler = _get_exchange_handlers()
    return await query_handler.handle_list_accounts(ListExchangeAccountsQuery(user_id=uid))


@router.delete("/accounts/{account_id}")
async def delete_account(request: Request, account_id: str):
    """删除交易所账户"""
    uid = _user_id(request)
    cmd_handler, _ = _get_exchange_handlers()
    return await cmd_handler.handle_delete_account(DeleteExchangeAccountCommand(user_id=uid, account_id=account_id))


@router.post("/accounts/{account_id}/test")
async def test_connection(request: Request, account_id: str):
    """测试交易所连接"""
    uid = _user_id(request)
    cmd_handler, _ = _get_exchange_handlers()
    return await cmd_handler.handle_test_connection(TestExchangeConnectionCommand(user_id=uid, account_id=account_id))


@router.post("/test-connection")
async def test_connection_payload(request: Request, payload: dict = None):
    """通过 payload 测试交易所连接"""
    uid = _user_id(request)
    account_id = str((payload or {}).get("account_id") or "")
    if account_id:
        cmd_handler, _ = _get_exchange_handlers()
        return await cmd_handler.handle_test_connection(
            TestExchangeConnectionCommand(user_id=uid, account_id=account_id)
        )
    return {"code": 1, "data": None, "message": "account_id required"}


@router.post("/order")
async def place_order(request: Request, payload: dict = None):
    """下单（ADR-056：守门 + 幂等 + 留痕；失败按语义返回 4xx/5xx）

    失败不再返回 HTTP 200 + code:1 —— 前端只看状态码会把"下单失败"当成功。
    """
    uid = _user_id(request)
    cmd_handler, _ = _get_exchange_handlers()
    try:
        return await cmd_handler.handle_place_order(PlaceExchangeOrderCommand(user_id=uid, payload=payload or {}))
    except AccountNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except OrderRequestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OrderRejectedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ExchangeExecutionError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/positions/{account_id}")
async def get_positions(request: Request, account_id: str):
    """获取持仓"""
    uid = _user_id(request)
    _, query_handler = _get_exchange_handlers()
    return await query_handler.handle_get_positions(GetExchangePositionsQuery(user_id=uid, account_id=account_id))
