"""
Alert Repository Layer
======================
Alert 业务域的数据访问层（Repository），封装所有数据库 CRUD 操作和序列化逻辑。

层级：Repository 层
依赖：backend.src.db.models.alert, backend.src.shared.core.helpers
"""

from __future__ import annotations

import json
import logging
import sqlite3
from typing import TYPE_CHECKING

from backend.src.db.engine import SessionLocal
from backend.src.db.models.alert import AlertChannelSettings, AlertEvent, AlertRule
from backend.src.shared.core.config import settings
from backend.src.shared.core.helpers import json_dumps, json_loads, utc_now_iso

if TYPE_CHECKING:
    from backend.src.shared.schemas.alert import AlertEventCreate, AlertRuleCreate, AlertRuleUpdate

logger = logging.getLogger(__name__)

# ── 连接工具 ────────────────────────────────────────────────────────────────


def _db_conn() -> sqlite3.Connection:
    """返回 unified.db 的 raw sqlite3 连接（row_factory=Row）。"""
    conn = sqlite3.connect(str(settings.DB_DIR / "unified.db"), timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


# ── 规范化 / 序列化 ──────────────────────────────────────────────────────────


def _get_field(obj, field: str, default=None):
    """从对象或字典中安全获取字段值"""
    if isinstance(obj, dict):
        return obj.get(field, default)
    return getattr(obj, field, default)


def normalize_rule(rule: AlertRule | sqlite3.Row | dict) -> dict:
    """
    将 AlertRule ORM 对象（或 sqlite3.Row）规范化为统一 dict。
    用于 API 响应和引擎层。
    """
    # 从 sqlite3.Row 或 dict 中提取 condition
    condition_raw = _get_field(rule, "condition", "{}")

    if isinstance(condition_raw, str):
        try:
            condition: dict = json.loads(condition_raw)
        except (json.JSONDecodeError, TypeError):
            logger.warning("规则 %s 的 condition 无法解析: %s", _get_field(rule, "id", "?"), condition_raw)
            condition = {}
    elif isinstance(condition_raw, dict):
        condition = condition_raw
    else:
        condition = {}

    return {
        "id": _get_field(rule, "id", ""),
        "name": _get_field(rule, "name", "") or "",
        "metric": condition.get("metric") or _get_field(rule, "rule_type", "") or "",
        "operator": condition.get("operator") or ">",
        "threshold": float(condition.get("threshold") or 0),
        "frequency": condition.get("frequency") or "realtime",
        "channels": condition.get("channels") or ["email"],
        "channel_config": dict(condition.get("channel_config") or {}),
        "enabled": bool(_get_field(rule, "is_active", True)),
        "description": condition.get("description") or "",
        "created_at": _get_field(rule, "created_at", None),
        "updated_at": _get_field(rule, "updated_at", None),
        "trigger_count": int(_get_field(rule, "trigger_count", 0) or 0),
        "last_triggered": _get_field(rule, "last_triggered", None),
    }


def normalize_history(event: AlertEvent, rule_map: dict[str, dict]) -> dict:
    """将 AlertEvent ORM 对象规范化为历史响应 dict。"""
    payload = json_loads(event.payload, {})
    rule = rule_map.get(event.rule_id or "", {})
    return {
        "id": event.id,
        "rule_id": event.rule_id,
        "rule_name": rule.get("name") or payload.get("rule_name") or "",
        "metric": payload.get("metric") or rule.get("metric") or "",
        "current_value": float(payload.get("current_value") or 0),
        "threshold": float(payload.get("threshold") or rule.get("threshold") or 0),
        "operator": payload.get("operator") or rule.get("operator") or ">",
        "severity": event.severity or "info",
        "message": event.message or "",
        "channels": payload.get("channels") or rule.get("channels") or [],
        "triggered_at": event.created_at,
        "read_at": event.read_at,
        "resolved_at": event.resolved_at,
    }


# ── Repository 类 ───────────────────────────────────────────────────────────


class AlertRepository:
    """Alert 数据访问层，提供所有数据库操作。"""

    # ── 规则 CRUD ───────────────────────────────────────────────────────────

    def list_rules(self, user_id: str) -> list[dict]:
        """获取用户所有告警规则（按创建时间倒序）。"""
        with SessionLocal() as db:
            rules = db.query(AlertRule).filter(AlertRule.user_id == user_id).order_by(AlertRule.created_at.desc()).all()
            return [normalize_rule(r) for r in rules]

    def get_rule(self, rule_id: str, user_id: str) -> AlertRule | None:
        """根据 ID 获取单个规则。"""
        with SessionLocal() as db:
            return db.query(AlertRule).filter(AlertRule.id == rule_id, AlertRule.user_id == user_id).first()

    def create_rule(self, user_id: str, data: AlertRuleCreate) -> dict:
        """创建新告警规则。"""
        now = utc_now_iso()
        condition = {
            "metric": data.metric,
            "operator": data.operator,
            "threshold": data.threshold,
            "frequency": data.frequency,
            "channels": data.channels,
            "channel_config": data.channel_config,
            "description": data.description or "",
        }

        from uuid import uuid4

        with SessionLocal() as db:
            rule = AlertRule(
                id=str(uuid4()),
                user_id=user_id,
                name=data.name,
                rule_type=data.metric,
                condition=json_dumps(condition),
                is_active=1 if data.enabled else 0,
                created_at=now,
                updated_at=now,
            )
            db.add(rule)
            db.commit()
            db.refresh(rule)
            return normalize_rule(rule)

    def update_rule(self, rule_id: str, user_id: str, data: AlertRuleUpdate) -> AlertRule | None:
        """更新告警规则。返回更新后的 ORM 对象。"""
        with SessionLocal() as db:
            rule = db.query(AlertRule).filter(AlertRule.id == rule_id, AlertRule.user_id == user_id).first()
            if not rule:
                return None

            current_condition = json_loads(rule.condition, {})
            update_data = data.model_dump(exclude_none=True)

            # 把 condition 内字段合并进 condition JSON
            for field in ("metric", "operator", "threshold", "frequency", "channels", "channel_config", "description"):
                if field in update_data:
                    current_condition[field] = update_data.pop(field)

            if "name" in update_data:
                rule.name = update_data.pop("name")
            if "enabled" in update_data:
                rule.is_active = 1 if update_data.pop("enabled") else 0
            if current_condition:
                rule.condition = json_dumps(current_condition)
                rule.rule_type = current_condition.get("metric") or rule.rule_type
            rule.updated_at = utc_now_iso()

            db.commit()
            db.refresh(rule)
            return rule

    def delete_rule(self, rule_id: str, user_id: str) -> bool:
        """删除告警规则。返回是否成功。"""
        with SessionLocal() as db:
            rule = db.query(AlertRule).filter(AlertRule.id == rule_id, AlertRule.user_id == user_id).first()
            if not rule:
                return False
            db.delete(rule)
            db.commit()
            return True

    def toggle_rule(self, rule_id: str, user_id: str) -> AlertRule | None:
        """切换规则启用状态。返回更新后的 ORM 对象。"""
        with SessionLocal() as db:
            rule = db.query(AlertRule).filter(AlertRule.id == rule_id, AlertRule.user_id == user_id).first()
            if not rule:
                return None
            rule.is_active = 0 if rule.is_active else 1
            rule.updated_at = utc_now_iso()
            db.commit()
            db.refresh(rule)
            return rule

    # ── 历史事件 CRUD ──────────────────────────────────────────────────────

    def get_history(self, user_id: str, limit: int = 100, offset: int = 0) -> tuple[list[dict], int]:
        """
        获取告警触发历史。
        返回 (events, total) 元组。
        """
        with SessionLocal() as db:
            rules = db.query(AlertRule).filter(AlertRule.user_id == user_id).all()
            rule_map = {r.id: normalize_rule(r) for r in rules}
            rule_ids = list(rule_map.keys())
            if not rule_ids:
                return [], 0

            total = db.query(AlertEvent).filter(AlertEvent.rule_id.in_(rule_ids)).count()
            events = (
                db.query(AlertEvent)
                .filter(AlertEvent.rule_id.in_(rule_ids))
                .order_by(AlertEvent.created_at.desc())
                .offset(offset)
                .limit(limit)
                .all()
            )
            return [normalize_history(e, rule_map) for e in events], total

    def add_history(self, user_id: str, data: AlertEventCreate) -> dict | None:
        """手动写入一条告警历史。返回事件 dict。"""
        with SessionLocal() as db:
            rule = db.query(AlertRule).filter(AlertRule.id == data.rule_id, AlertRule.user_id == user_id).first()
            if not rule:
                return None

            from uuid import uuid4

            triggered_at = data.triggered_at or utc_now_iso()
            event = AlertEvent(
                id=data.id or str(uuid4()),
                rule_id=data.rule_id,
                severity=data.severity,
                message=data.message,
                payload=json_dumps(data.payload),
                created_at=triggered_at,
                read_at=data.read_at,
                resolved_at=data.resolved_at,
            )
            db.add(event)

            rule.trigger_count = (rule.trigger_count or 0) + 1
            rule.last_triggered = triggered_at
            rule.updated_at = utc_now_iso()

            db.commit()
            db.refresh(event)
            return {
                "id": event.id,
                "rule_id": event.rule_id,
                "severity": event.severity,
                "message": event.message,
                "payload": json_loads(event.payload, {}),
                "created_at": event.created_at,
                "read_at": event.read_at,
                "resolved_at": event.resolved_at,
            }

    def clear_history(self, user_id: str) -> None:
        """清空用户所有告警历史。"""
        with SessionLocal() as db:
            rule_ids = [
                r.id for r in db.query(AlertRule).filter(AlertRule.user_id == user_id).with_entities(AlertRule.id).all()
            ]
            if rule_ids:
                db.query(AlertEvent).filter(AlertEvent.rule_id.in_(rule_ids)).delete(synchronize_session=False)
                db.commit()

    # ── 渠道配置 ─────────────────────────────────────────────────────────────

    def get_channel_settings(self) -> dict:
        """获取通知渠道配置。"""
        with SessionLocal() as db:
            row = db.get(AlertChannelSettings, 1)
            if not row:
                return {
                    "smtp_host": "smtp.qq.com",
                    "smtp_port": 587,
                    "smtp_user": "",
                    "smtp_pass_set": False,
                    "smtp_from": "",
                    "wechat_webhook": "",
                    "sms_api_url": "",
                }
            return {
                "smtp_host": row.smtp_host or "",
                "smtp_port": int(row.smtp_port or 587),
                "smtp_user": row.smtp_user or "",
                "smtp_pass_set": bool(row.smtp_pass),
                "smtp_from": row.smtp_from or "",
                "wechat_webhook": row.wechat_webhook or "",
                "sms_api_url": row.sms_api_url or "",
                "updated_at": row.updated_at,
            }

    def update_channel_settings(self, data: dict) -> dict:
        """更新通知渠道配置。返回更新后的配置 dict。"""
        with SessionLocal() as db:
            row = db.get(AlertChannelSettings, 1)
            if not row:
                row = AlertChannelSettings(id=1, updated_at=utc_now_iso())
                db.add(row)

            allowed = ["smtp_host", "smtp_port", "smtp_user", "smtp_from", "wechat_webhook", "sms_api_url"]
            for key in allowed:
                if key in data:
                    setattr(row, key, data[key])
            if data.get("smtp_pass"):
                row.smtp_pass = data["smtp_pass"]
            row.updated_at = utc_now_iso()
            db.commit()
            db.refresh(row)
            return {
                "smtp_host": row.smtp_host or "",
                "smtp_port": int(row.smtp_port or 587),
                "smtp_user": row.smtp_user or "",
                "smtp_pass_set": bool(row.smtp_pass),
                "smtp_from": row.smtp_from or "",
                "wechat_webhook": row.wechat_webhook or "",
                "sms_api_url": row.sms_api_url or "",
                "updated_at": row.updated_at,
            }

    # ── 迁移已废弃（数据已迁移至 unified.db） ─────────────────────────────────
