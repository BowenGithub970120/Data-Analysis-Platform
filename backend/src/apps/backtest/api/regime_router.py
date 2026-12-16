"""
市场环境识别 API 路由
=====================

所有接口挂载于 /api/regime/*
认证：使用 get_current_user 依赖注入。
"""

import logging

from fastapi import APIRouter, Depends, Request

from backend.src.apps import ROUTER_PREFIX
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.helpers import extract_user_id as _user_id

from ..application.dependencies import get_regime_handler

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{ROUTER_PREFIX}/regime", tags=["市场环境识别"], dependencies=[Depends(get_current_user)])


@router.post("/analyze")
async def analyze_regime(request: Request, payload: dict = None, handler=Depends(get_regime_handler)):
    """检测市场环境"""
    uid = _user_id(request)
    return await handler.detect_regime(uid, payload or {})


@router.post("/detect")
async def detect_regime(request: Request, payload: dict = None, handler=Depends(get_regime_handler)):
    """检测市场环境（兼容端点）"""
    uid = _user_id(request)
    return await handler.detect_regime(uid, payload or {})


@router.get("/history")
async def get_regime_history(
    request: Request,
    symbol: str = "000001.SZ",
    timeframe: str = "1d",
    handler=Depends(get_regime_handler),
):
    """获取市场环境历史"""
    uid = _user_id(request)
    return await handler.get_regime_history(uid, symbol, timeframe)
