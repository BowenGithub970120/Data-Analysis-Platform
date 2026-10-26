"""
风控规则持久化存储（ADR-056 决策 2）
====================================

历史问题（2026-10-25 架构审计 v2 P0-2）：风控规则只存在于
``api/risk_manager_router.py`` 的**进程内 dict**（``_risk_rules``），
而下单路径 ``exchange_service.place_order`` **从不读取它**——
即"UI 上配了风控，后端一笔都不拦"。本模块把规则落到 DB 并按 user_id 隔离，
供下单守门真实执行。

执行点分类（架构约束：**不留虚假选项**）
----------------------------------------
- ``order_time``（下单时可判定）：``daily_trade_limit``（今日下单次数）、
  ``max_order_amount``（单笔金额上限，threshold>0 才生效）。
- ``monitoring``（需要账户权益/行情序列，下单时不可判定）：``max_drawdown``、
  ``single_position_limit``、``volatility_circuit_breaker``。
  这三类由监控/熔断回路执行，**当前未接线**——``enforcement_point`` 字段会明确
  标出，避免 UI 误以为"配了就拦"。

本模块是同步实现（SQLAlchemy sync session）。调用方（async 端点）应通过
``starlette.concurrency.run_in_threadpool`` 调用，避免阻塞事件循环。
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

from sqlalchemy.orm import Session

from backend.src.db.engine import get_sync_session
from backend.src.db.models.exchange import RiskRuleORM

logger = logging.getLogger(__name__)


def _commit(db: Session) -> None:
    """提交当前工作单元。

    SQLAlchemy 的 Session 本身即 unit of work：事务边界在应用层，
    基础设施层只在 Session 内提交（ADR-037）。
    """
    db.commit()


# ── 规则类型 → 执行点 ──────────────────────────────────────────────────────
ORDER_TIME_RULE_TYPES: frozenset[str] = frozenset({"daily_trade_limit", "max_order_amount"})
MONITORING_RULE_TYPES: frozenset[str] = frozenset(
    {"max_drawdown", "single_position_limit", "volatility_circuit_breaker"}
)

# 预置默认风控规则（首次访问时按 user 播种；原为全局共享，现按 user_id 隔离）
DEFAULT_RULES: list[dict[str, Any]] = [
    {
        "id": "risk_default_drawdown",
        "name": "最大回撤限制",
        "rule_type": "max_drawdown",
        "description": "当账户日内最大回撤超过阈值时触发风控，阻止新开仓",
        "threshold_value": 8.0,
        "severity": "block",
        "status": "active",
        "scope": "global",
        "cooldown_seconds": 3600,
        "metadata": {"unit": "percent", "lookback": "daily"},
    },
    {
        "id": "risk_default_position_limit",
        "name": "单标的持仓上限",
        "rule_type": "single_position_limit",
        "description": "限制单一标的占总资金的比例上限",
        "threshold_value": 20.0,
        "severity": "block",
        "status": "active",
        "scope": "global",
        "cooldown_seconds": 0,
        "metadata": {"unit": "percent", "base": "total_equity"},
    },
    {
        "id": "risk_default_daily_trade_limit",
        "name": "每日交易次数限制",
        "rule_type": "daily_trade_limit",
        "description": "限制每个账户每日最大交易次数，防止过度交易",
        "threshold_value": 50.0,
        "severity": "warn",
        "status": "active",
        "scope": "global",
        "cooldown_seconds": 0,
        "metadata": {"unit": "count", "reset": "daily"},
    },
    {
        "id": "risk_default_volatility_breaker",
        "name": "异常波动熔断",
        "rule_type": "volatility_circuit_breaker",
        "description": "当标的短时间内波动超过阈值时触发熔断，暂停该标的交易",
        "threshold_value": 5.0,
        "severity": "liquidate",
        "status": "active",
        "scope": "global",
        "cooldown_seconds": 1800,
        "metadata": {"unit": "percent", "window": "5min", "trigger": "intraday"},
    },
    {
        "id": "risk_default_max_order_amount",
        "name": "单笔下单金额上限",
        "rule_type": "max_order_amount",
        "description": "单笔下单金额上限（threshold>0 时生效；0 表示不额外限制，账户限额兜底）",
        "threshold_value": 0.0,
        "severity": "block",
        "status": "active",
        "scope": "global",
        "cooldown_seconds": 0,
        "metadata": {"unit": "quote_amount"},
    },
]


def _now() -> str:
    from datetime import datetime

    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def enforcement_point(rule_type: str) -> str:
    """规则执行点：order_time（下单时拦）/ monitoring（监控回路，当前未接线）。"""
    if rule_type in ORDER_TIME_RULE_TYPES:
        return "order_time"
    if rule_type in MONITORING_RULE_TYPES:
        return "monitoring"
    return "unknown"


def _row_to_dict(row: RiskRuleORM) -> dict[str, Any]:
    data = row.to_dict()
    data["enforcement_point"] = enforcement_point(row.rule_type)
    return data


def ensure_user_rules(user_id: str) -> None:
    """首次访问该用户时播种默认规则（幂等）。"""
    if not user_id:
        return
    with get_sync_session() as db:
        existing = db.query(RiskRuleORM).filter(RiskRuleORM.user_id == user_id).count()
        if existing:
            return
        for rule in DEFAULT_RULES:
            db.add(
                RiskRuleORM(
                    id=uuid.uuid4().hex,
                    user_id=user_id,
                    is_default=1,
                    name=rule["name"],
                    rule_type=rule["rule_type"],
                    description=rule["description"],
                    threshold_value=rule["threshold_value"],
                    severity=rule["severity"],
                    status=rule["status"],
                    scope=rule["scope"],
                    cooldown_seconds=rule["cooldown_seconds"],
                    metadata_json=json.dumps(rule["metadata"], ensure_ascii=False),
                )
            )
        _commit(db)
        logger.info("[RiskRuleStore] 已为用户 %s 播种 %d 条默认风控规则", user_id, len(DEFAULT_RULES))


def list_rules(user_id: str) -> list[dict[str, Any]]:
    ensure_user_rules(user_id)
    with get_sync_session() as db:
        rows = db.query(RiskRuleORM).filter(RiskRuleORM.user_id == user_id).order_by(RiskRuleORM.id).all()
        return [_row_to_dict(r) for r in rows]


def get_rule(user_id: str, rule_id: str) -> dict[str, Any] | None:
    ensure_user_rules(user_id)
    with get_sync_session() as db:
        row = db.query(RiskRuleORM).filter(RiskRuleORM.user_id == user_id, RiskRuleORM.id == rule_id).first()
        return _row_to_dict(row) if row else None


def get_rule_by_type(user_id: str, rule_type: str) -> dict[str, Any] | None:
    """按规则类型取一条规则（默认规则 id 是每用户生成的 uuid，类型才是稳定键）。"""
    ensure_user_rules(user_id)
    with get_sync_session() as db:
        row = db.query(RiskRuleORM).filter(RiskRuleORM.user_id == user_id, RiskRuleORM.rule_type == rule_type).first()
        return _row_to_dict(row) if row else None


def create_rule(user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """创建/更新一条规则。

    唯一键是 (user_id, rule_type) —— 同一用户同一类型只允许一条，
    故同类型重复创建按"更新"处理（upsert），而不是抛唯一约束冲突。
    """
    ensure_user_rules(user_id)
    with get_sync_session() as db:
        existing = (
            db.query(RiskRuleORM)
            .filter(
                RiskRuleORM.user_id == user_id,
                RiskRuleORM.rule_type == str(payload.get("rule_type") or ""),
            )
            .first()
        )
        if existing is not None:
            return update_rule(user_id, existing.id, payload) or _row_to_dict(existing)
        row = RiskRuleORM(
            user_id=user_id,
            name=payload.get("name") or "自定义规则",
            rule_type=str(payload.get("rule_type") or ""),
            description=payload.get("description") or "",
            threshold_value=float(payload.get("threshold_value") or 0.0),
            severity=str(payload.get("severity") or "block"),
            status=str(payload.get("status") or "active"),
            scope=payload.get("scope") or "global",
            cooldown_seconds=int(payload.get("cooldown_seconds") or 0),
            metadata_json=json.dumps(payload.get("metadata") or {}, ensure_ascii=False),
        )
        db.add(row)
        _commit(db)
        db.refresh(row)
        return _row_to_dict(row)


def update_rule(user_id: str, rule_id: str, fields: dict[str, Any]) -> dict[str, Any] | None:
    with get_sync_session() as db:
        row = db.query(RiskRuleORM).filter(RiskRuleORM.user_id == user_id, RiskRuleORM.id == rule_id).first()
        if row is None:
            return None
        for key, value in fields.items():
            if value is None:
                continue
            if key == "metadata":
                row.metadata_json = json.dumps(value, ensure_ascii=False)
            elif key == "threshold_value":
                row.threshold_value = float(value)
            elif key == "cooldown_seconds":
                row.cooldown_seconds = int(value)
            elif key in ("name", "description", "scope", "severity", "status", "rule_type"):
                setattr(row, key, str(value))
        row.updated_at = _now()
        _commit(db)
        db.refresh(row)
        return _row_to_dict(row)


def delete_rule(user_id: str, rule_id: str) -> bool:
    with get_sync_session() as db:
        row = db.query(RiskRuleORM).filter(RiskRuleORM.user_id == user_id, RiskRuleORM.id == rule_id).first()
        if row is None:
            return False
        if int(row.is_default or 0) == 1:
            raise ValueError("默认规则不可删除，可改为 DISABLED 状态")
        db.delete(row)
        _commit(db)
        return True


def reset_rule(user_id: str, rule_id: str) -> dict[str, Any] | None:
    return update_rule(
        user_id,
        rule_id,
        {"status": "active", "trigger_count": 0, "last_triggered_at": None},
    )


def check_order_time_rules(
    user_id: str,
    *,
    amount: float,
    today_order_count: int,
) -> tuple[bool, str, str | None]:
    """下单时执行的风控规则检查。

    Returns:
        (blocked, reason, rule_id)

    仅 ``severity`` 为 block/liquidate 且 ``status`` 为 active 的规则会拦截；
    ``warn`` 级只记录不拦截（与原语义一致）。``max_order_amount`` 的
    ``threshold_value <= 0`` 视为"未设额外上限"（账户限额才是硬底线）。
    """
    ensure_user_rules(user_id)
    with get_sync_session() as db:
        rows = (
            db.query(RiskRuleORM)
            .filter(
                RiskRuleORM.user_id == user_id,
                RiskRuleORM.status == "active",
                RiskRuleORM.rule_type.in_(tuple(ORDER_TIME_RULE_TYPES)),
            )
            .all()
        )
        rules = [_row_to_dict(r) for r in rows]

    for rule in rules:
        if rule["severity"] not in ("block", "liquidate"):
            continue
        threshold = float(rule["threshold_value"] or 0.0)
        if rule["rule_type"] == "max_order_amount":
            if threshold > 0 and amount > threshold:
                return True, f"单笔下单金额 {amount} 超过风控上限 {threshold}", rule["id"]
        elif rule["rule_type"] == "daily_trade_limit":
            if threshold > 0 and today_order_count >= threshold:
                return True, f"今日下单次数 {today_order_count} 已达上限 {threshold}", rule["id"]
    return False, "", None
