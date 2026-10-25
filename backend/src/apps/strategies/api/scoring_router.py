"""
策略评分 API 路由
==================

所有接口挂载于 /api/v1/scoring/*
认证：使用 get_current_user 依赖注入。
"""

import logging

from fastapi import APIRouter, Depends, Request

from backend.src.apps import ROUTER_PREFIX
from backend.src.apps.backtest.infrastructure.scoring_service import ScoringService
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.helpers import extract_user_id as _user_id

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{ROUTER_PREFIX}/scoring", tags=["策略评分"], dependencies=[Depends(get_current_user)])

_svc = ScoringService()


@router.post("/evaluate")
async def evaluate_score(request: Request, payload: dict = None):
    """对回测结果进行评分"""
    uid = _user_id(request)
    return await _svc.score_result(uid, payload or {})


@router.post("/score")
async def score_result(request: Request, payload: dict = None):
    """对回测结果进行评分（兼容端点）"""
    uid = _user_id(request)
    return await _svc.score_result(uid, payload or {})


@router.post("/rank")
async def rank_results(request: Request, payload: dict = None):
    """对多个回测结果进行排名"""
    uid = _user_id(request)
    return await _svc.rank_results(uid, payload or {})
