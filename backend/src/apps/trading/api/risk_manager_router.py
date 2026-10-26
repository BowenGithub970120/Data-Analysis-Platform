"""
risk_manager_router.py
======================
风控管理 REST API 路由（薄层编排）。

提供交易风控规则的 CRUD 与状态查询：
- 最大回撤限制 (max_drawdown)
- 单标的持仓上限 (single_position_limit)
- 每日交易次数限制 (daily_trade_limit)
- 异常波动熔断 (volatility_circuit_breaker)

Phase 2 (2026-07) — 参考 vnpy RiskManager
"""

from __future__ import annotations

import logging

try:
    from enum import StrEnum
except ImportError:
    from backend.src.shared.core.enum_compat import StrEnum  # Python 3.10 fallback
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from backend.src.apps import ROUTER_PREFIX
from backend.src.apps.trading.infrastructure import risk_rule_store
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.helpers import extract_user_id as _user_id

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{ROUTER_PREFIX}/risk", tags=["风控管理"], dependencies=[Depends(get_current_user)])

# ── 声明式注册元信息 ──────────────────────────────────────────────────────
__router_meta__ = {"router": {"domain": "Quant", "prefix": "/api/v1/risk", "tags": ["风控管理"]}}


# ══════════════════════════════════════════════════════════════════════════════
# 枚举与数据模型
# ══════════════════════════════════════════════════════════════════════════════


class RiskRuleType(StrEnum):
    """风控规则类型"""

    MAX_DRAWDOWN = "max_drawdown"
    SINGLE_POSITION_LIMIT = "single_position_limit"
    DAILY_TRADE_LIMIT = "daily_trade_limit"
    VOLATILITY_BREAKER = "volatility_circuit_breaker"
    # 单笔下单金额上限（ADR-056：下单守门实装项；缺它则限额规则无法经 API 创建）
    MAX_ORDER_AMOUNT = "max_order_amount"


class RiskRuleStatus(StrEnum):
    """风控规则状态"""

    ACTIVE = "active"
    PAUSED = "paused"
    TRIGGERED = "triggered"
    DISABLED = "disabled"


class RiskRuleSeverity(StrEnum):
    """触发后处理级别"""

    WARN = "warn"  # 仅告警
    BLOCK = "block"  # 阻止新交易
    LIQUIDATE = "liquidate"  # 平仓


# ── Request schemas ───────────────────────────────────────────────────────────


class RiskRuleCreate(BaseModel):
    """创建风控规则请求"""

    name: str = Field(..., min_length=1, max_length=100, description="规则名称")
    rule_type: RiskRuleType = Field(..., description="规则类型")
    description: str = Field("", max_length=500, description="规则描述")
    threshold_value: float = Field(..., description="阈值（百分比/金额/次数）")
    severity: RiskRuleSeverity = Field(default=RiskRuleSeverity.BLOCK, description="触发后处理级别")
    scope: str = Field(default="global", description="作用范围: global | strategy:<id> | symbol:<code>")
    cooldown_seconds: int = Field(default=300, ge=0, description="触发后冷却时间（秒）")
    metadata: dict[str, Any] = Field(default_factory=dict, description="扩展配置")


class RiskRuleUpdate(BaseModel):
    """更新风控规则请求（全字段可选）"""

    name: str | None = Field(None, max_length=100)
    description: str | None = Field(None, max_length=500)
    threshold_value: float | None = Field(None)
    severity: RiskRuleSeverity | None = None
    status: RiskRuleStatus | None = None
    scope: str | None = None
    cooldown_seconds: int | None = Field(None, ge=0)
    metadata: dict[str, Any] | None = None


# ── Response schemas ──────────────────────────────────────────────────────────


class RiskRuleOut(BaseModel):
    """风控规则响应"""

    id: str
    name: str
    rule_type: RiskRuleType
    description: str
    threshold_value: float
    severity: RiskRuleSeverity
    status: RiskRuleStatus
    scope: str
    cooldown_seconds: int
    metadata: dict[str, Any]
    trigger_count: int = 0
    last_triggered_at: str | None = None
    created_at: str
    updated_at: str
    # 规则执行点：order_time（下单时拦）/ monitoring（监控回路，当前未接线）
    enforcement_point: str = "unknown"


class RiskOverview(BaseModel):
    """风控总览"""

    total_rules: int
    active_rules: int
    triggered_rules: int
    rules: list[RiskRuleOut]


# ══════════════════════════════════════════════════════════════════════════════
# API 端点
# ══════════════════════════════════════════════════════════════════════════════


@router.get("/overview", response_model=RiskOverview)
async def get_risk_overview(request: Request):
    """获取风控总览（当前用户的规则及其状态）"""
    uid = _user_id(request)
    raw = await run_in_threadpool(risk_rule_store.list_rules, uid)
    rules = [_to_out(r) for r in raw]
    return RiskOverview(
        total_rules=len(rules),
        active_rules=sum(1 for r in rules if r.status == RiskRuleStatus.ACTIVE),
        triggered_rules=sum(1 for r in rules if r.status == RiskRuleStatus.TRIGGERED),
        rules=rules,
    )


@router.get("/rules", response_model=list[RiskRuleOut])
async def list_risk_rules(request: Request):
    """列出当前用户的风控规则"""
    uid = _user_id(request)
    raw = await run_in_threadpool(risk_rule_store.list_rules, uid)
    return [_to_out(r) for r in raw]


@router.get("/rules/{rule_id}", response_model=RiskRuleOut)
async def get_risk_rule(rule_id: str, request: Request):
    """获取单条风控规则详情"""
    uid = _user_id(request)
    rule = await run_in_threadpool(risk_rule_store.get_rule, uid, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail=f"风控规则 {rule_id} 不存在")
    return _to_out(rule)


@router.post("/rules", response_model=RiskRuleOut, status_code=201)
async def create_risk_rule(body: RiskRuleCreate, request: Request):
    """创建自定义风控规则（归属当前用户）"""
    uid = _user_id(request)
    rule = await run_in_threadpool(
        risk_rule_store.create_rule,
        uid,
        {
            "name": body.name,
            "rule_type": str(body.rule_type),
            "description": body.description,
            "threshold_value": body.threshold_value,
            "severity": str(body.severity),
            "status": str(RiskRuleStatus.ACTIVE),
            "scope": body.scope,
            "cooldown_seconds": body.cooldown_seconds,
            "metadata": body.metadata,
        },
    )
    logger.info("[RiskManager] 创建风控规则 %s (type=%s, by=%s)", rule["id"], body.rule_type, uid)
    return _to_out(rule)


@router.put("/rules/{rule_id}", response_model=RiskRuleOut)
async def update_risk_rule(rule_id: str, body: RiskRuleUpdate, request: Request):
    """更新风控规则（仅限本人规则）"""
    uid = _user_id(request)
    update_fields = {
        key: (str(value) if isinstance(value, RiskRuleStatus | RiskRuleSeverity) else value)
        for key, value in body.model_dump(exclude_none=True).items()
    }
    rule = await run_in_threadpool(risk_rule_store.update_rule, uid, rule_id, update_fields)
    if not rule:
        raise HTTPException(status_code=404, detail=f"风控规则 {rule_id} 不存在")
    logger.info("[RiskManager] 更新风控规则 %s: %s", rule_id, list(update_fields.keys()))
    return _to_out(rule)


@router.delete("/rules/{rule_id}", status_code=204)
async def delete_risk_rule(rule_id: str, request: Request):
    """删除风控规则（仅允许删除自定义规则）"""
    uid = _user_id(request)
    try:
        ok = await run_in_threadpool(risk_rule_store.delete_rule, uid, rule_id)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not ok:
        raise HTTPException(status_code=404, detail=f"风控规则 {rule_id} 不存在")
    logger.info("[RiskManager] 删除风控规则 %s", rule_id)
    return None


@router.post("/rules/{rule_id}/reset")
async def reset_risk_rule(rule_id: str, request: Request):
    """重置已触发的风控规则为 ACTIVE 状态"""
    uid = _user_id(request)
    rule = await run_in_threadpool(risk_rule_store.reset_rule, uid, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail=f"风控规则 {rule_id} 不存在")
    logger.info("[RiskManager] 重置风控规则 %s", rule_id)
    return {"message": f"规则 {rule_id} 已重置", "rule": _to_out(rule)}


# ══════════════════════════════════════════════════════════════════════════════
# 辅助函数
# ══════════════════════════════════════════════════════════════════════════════


def _to_out(rule: dict[str, Any]) -> RiskRuleOut:
    return RiskRuleOut(
        id=rule["id"],
        name=rule["name"],
        rule_type=rule["rule_type"],
        description=rule["description"],
        threshold_value=rule["threshold_value"],
        severity=rule["severity"],
        status=rule["status"],
        scope=rule["scope"],
        cooldown_seconds=rule["cooldown_seconds"],
        metadata=rule.get("metadata", {}),
        trigger_count=rule.get("trigger_count", 0),
        last_triggered_at=rule.get("last_triggered_at"),
        created_at=rule["created_at"],
        updated_at=rule["updated_at"],
        enforcement_point=rule.get("enforcement_point", "unknown"),
    )
