"""
量化监控告警 REST API 路由
==========================

提供告警规则 CRUD、告警历史查询、告警测试接口。

层级：Router 层（依赖注入模式）
业务逻辑委托给 AlertService 层。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from backend.src.apps.monitor.infrastructure.alert_service import AlertService, get_alert_service
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.helpers import extract_user_id as _user_id
from backend.src.shared.schemas.alert import (
    AlertEventCreate,
    AlertRuleCreate,
    AlertRuleUpdate,
)

router = APIRouter(prefix="/api/v1/alerts", tags=["量化监控告警"], dependencies=[Depends(get_current_user)])


# ── 路由端点 ────────────────────────────────────────────────────────────────


@router.get("/rules")
async def list_rules(request: Request, service: AlertService = Depends(get_alert_service)):
    """获取当前用户所有告警规则。"""
    uid = _user_id(request)
    return service.list_rules(uid)


@router.post("/rules")
async def create_rule(
    request: Request,
    body: AlertRuleCreate,
    service: AlertService = Depends(get_alert_service),
):
    """创建新告警规则。"""
    uid = _user_id(request)
    result = service.create_rule(uid, body.model_dump())
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error", "创建失败"))
    return result


@router.get("/history")
async def get_history(
    request: Request,
    limit: int = 100,
    offset: int = 0,
    service: AlertService = Depends(get_alert_service),
):
    """获取告警触发历史。"""
    uid = _user_id(request)
    return service.get_history(uid, limit, offset)


@router.post("/history")
async def add_history(
    request: Request,
    record: AlertEventCreate,
    service: AlertService = Depends(get_alert_service),
):
    """手动写入一条告警历史（内部使用）。"""
    uid = _user_id(request)
    result = service.add_history(uid, record.model_dump())
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail=result.get("error", "规则不存在"))
    return result


@router.delete("/history")
async def clear_history(request: Request, service: AlertService = Depends(get_alert_service)):
    """清空当前用户告警历史。"""
    uid = _user_id(request)
    return service.clear_history(uid)


@router.get("/metrics/supported")
async def get_supported_metrics(service: AlertService = Depends(get_alert_service)):
    """获取所有支持的告警指标列表（用于前端下拉）。"""
    return service.get_supported_metrics()


@router.get("/channel-settings")
async def get_channel_settings(service: AlertService = Depends(get_alert_service)):
    """获取通知渠道配置"""
    return service.get_channel_settings()


@router.put("/channel-settings")
async def update_channel_settings(
    request: Request,
    body: dict,
    service: AlertService = Depends(get_alert_service),
):
    """更新通知渠道配置"""
    result = service.update_channel_settings(body)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error", "更新失败"))
    return result.get("data", result)


@router.post("/channel-settings/test")
async def test_channel_settings(
    request: Request,
    body: dict,
    service: AlertService = Depends(get_alert_service),
):
    """测试通知渠道连通性"""
    return service.test_channel_settings(body)


@router.patch("/rules/{rule_id}/toggle")
async def toggle_rule(
    rule_id: str,
    request: Request,
    service: AlertService = Depends(get_alert_service),
):
    """启用/禁用告警规则。"""
    uid = _user_id(request)
    result = service.toggle_rule(uid, rule_id)
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail=result.get("error", "规则不存在"))
    return result


@router.post("/rules/{rule_id}/test")
async def test_rule(
    rule_id: str,
    request: Request,
    payload: dict,
    service: AlertService = Depends(get_alert_service),
):
    """测试告警规则（不实际发送通知）。"""
    uid = _user_id(request)
    result = service.test_rule(uid, rule_id, payload)
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail=result.get("error", "规则不存在"))
    return result


@router.put("/rules/{rule_id}")
async def update_rule(
    rule_id: str,
    request: Request,
    body: AlertRuleUpdate,
    service: AlertService = Depends(get_alert_service),
):
    """更新告警规则。"""
    uid = _user_id(request)
    result = service.update_rule(uid, rule_id, body.model_dump(exclude_none=True))
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail=result.get("error", "规则不存在"))
    return result


@router.delete("/rules/{rule_id}")
async def delete_rule(
    rule_id: str,
    request: Request,
    service: AlertService = Depends(get_alert_service),
):
    """删除告警规则。"""
    uid = _user_id(request)
    result = service.delete_rule(uid, rule_id)
    if not result.get("ok"):
        raise HTTPException(status_code=404, detail=result.get("error", "规则不存在"))
    return result
