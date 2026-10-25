"""
Quant Bridge Router
===================
仅保留仍在使用的模板桥接能力。

边界说明：
  - 策略模板迁移/浏览 → /api/strategy/bridge/library
  - 绩效分析 → /api/performance/*
  - 回测执行 → /api/backtrader/*
  - 因子分析 → /api/factor/*
  - 模拟交易 → /api/paper/*

本路由保留原因：前端模板中心仍通过其 /templates* 接口读取兼容模板清单。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from backend.src.apps import ROUTER_PREFIX
from backend.src.apps.system.infrastructure.quant_bridge.template_loader import get_template, list_templates
from backend.src.shared.core.auth import get_current_user

router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/quant-bridge", tags=["quant-bridge"], dependencies=[Depends(get_current_user)]
)


@router.get("/templates")
def templates(category: str | None = Query(default=None), keyword: str | None = Query(default=None)):
    return {"data": list_templates(category=category, keyword=keyword), "error": None, "message": "success"}


@router.get("/templates/{template_id}")
def template_detail(template_id: str):
    data = get_template(template_id)
    return {"data": data, "error": None, "message": "success" if data else "not_found"}
