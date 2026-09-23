"""
通知配置 + 推送 API 路由
==========================

所有接口挂载于 /api/v1/notification/*
认证：使用 get_current_user 依赖注入。
"""

import logging

from fastapi import APIRouter, Depends, Query, Request

from backend.src.apps.monitor.infrastructure.notification_service import NotificationService
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.helpers import extract_user_id as _user_id

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/notification", tags=["通知"], dependencies=[Depends(get_current_user)])

_svc = NotificationService()


# ── 通知配置 CRUD ──────────────────────────────────────────────


@router.post("/configs")
async def create_config(request: Request, payload: dict = None):
    """创建通知配置"""
    uid = _user_id(request)
    return await _svc.create_config(uid, payload or {})


@router.get("/configs")
async def list_configs(request: Request):
    """列出用户的通知配置"""
    uid = _user_id(request)
    return await _svc.list_configs(uid)


@router.get("/configs/{config_id}")
async def get_config(request: Request, config_id: str):
    """获取通知配置详情"""
    uid = _user_id(request)
    return await _svc.get_config(uid, config_id)


@router.put("/configs/{config_id}")
async def update_config(request: Request, config_id: str, payload: dict = None):
    """更新通知配置"""
    uid = _user_id(request)
    return await _svc.update_config(uid, config_id, payload or {})


@router.delete("/configs/{config_id}")
async def delete_config(request: Request, config_id: str):
    """删除通知配置"""
    uid = _user_id(request)
    return await _svc.delete_config(uid, config_id)


# ── 策略-通知绑定 ──────────────────────────────────────────────


@router.post("/bind")
async def bind_strategy(request: Request, payload: dict = None):
    """绑定策略到通知配置"""
    uid = _user_id(request)
    data = payload or {}
    return await _svc.bind_strategy(uid, str(data.get("strategy_id") or ""), str(data.get("config_id") or ""))


@router.post("/unbind")
async def unbind_strategy(request: Request, payload: dict = None):
    """解绑策略与通知配置"""
    uid = _user_id(request)
    data = payload or {}
    return await _svc.unbind_strategy(uid, str(data.get("strategy_id") or ""), str(data.get("config_id") or ""))


# ── 信号日志 ───────────────────────────────────────────────────


@router.get("/signals")
async def list_signal_logs(
    request: Request,
    strategy_id: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """列出信号日志"""
    uid = _user_id(request)
    return await _svc.list_signal_logs(uid, strategy_id, limit, offset)


# ── 测试通知 ───────────────────────────────────────────────────


@router.post("/test/{config_id}")
async def test_notify(request: Request, config_id: str):
    """测试通知发送"""
    uid = _user_id(request)
    return await _svc.test_notify(uid, config_id)


@router.post("/test")
async def test_notify_payload(request: Request, payload: dict = None):
    """测试通知发送（通过 payload）"""
    uid = _user_id(request)
    config_id = str((payload or {}).get("config_id") or "")
    if config_id:
        return await _svc.test_notify(uid, config_id)
    return {"code": 1, "data": None, "message": "config_id required"}
