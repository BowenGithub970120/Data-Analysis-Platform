"""
alert_scheduler_utils — 量化告警调度器公共工具函数
===================================================
从 alert_router.py 和 main.py 的交叉耦合中提取：
- _db_conn()        — unified.db 连接
- _serialize_rule_row() — sqlite3.Row → duck-typed proxy
- _normalize_rule() — ORM rule → AlertScheduler 兼容 dict

此模块只依赖 sqlite3 和 core.config，无业务逻辑，可被任何模块安全导入。
"""

from __future__ import annotations

import json
import logging
import sqlite3
from typing import Any

from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)


def _db_conn() -> sqlite3.Connection:
    """返回 unified.db 的 raw sqlite3 连接（row_factory=Row）。"""
    conn = sqlite3.connect(str(settings.DB_DIR / "unified.db"), timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


class _RowProxy:
    """
    sqlite3.Row 的 duck-typing 代理，使 Row 可通过属性访问。

    sqlite3.Row 已支持 __getattr__，但为兼容 AlertRule ORM 对象的属性访问
    模式（.condition 等 JSON 字段），统一通过此类代理。
    """

    __slots__ = ("_r",)

    def __init__(self, r: sqlite3.Row) -> None:
        self._r = r

    def __getattr__(self, key: str) -> Any:
        return self._r[key]


def _serialize_rule_row(row: sqlite3.Row) -> _RowProxy:
    """将 sqlite3.Row 转换为支持属性访问的 proxy 对象。"""
    return _RowProxy(row)


def _normalize_rule(rule: Any) -> dict[str, Any]:
    """
    将 AlertRule ORM 对象（或 _RowProxy 代理）规范化为 AlertScheduler 所需的 dict。

    两种来源结构：
    - AlertRule ORM:  .condition 是 JSON 字符串，需 json_load
    - _RowProxy (raw): .condition 已经是 python dict（sqlite3.Row 访问后直接可用）
    """
    # 支持两种 condition 来源：str 或 dict
    condition_raw = rule.condition
    if isinstance(condition_raw, str):
        try:
            condition: dict[str, Any] = json.loads(condition_raw)
        except (json.JSONDecodeError, TypeError):
            logger.warning("规则 %s 的 condition 无法解析: %s", getattr(rule, "id", "?"), condition_raw)
            condition = {}
    elif isinstance(condition_raw, dict):
        condition = condition_raw
    else:
        condition = {}

    return {
        "id": rule.id,
        "name": getattr(rule, "name", "") or "",
        "metric": condition.get("metric") or getattr(rule, "rule_type", "") or "",
        "operator": condition.get("operator") or ">",
        "threshold": float(condition.get("threshold") or 0),
        "frequency": condition.get("frequency") or "realtime",
        "channels": condition.get("channels") or ["email"],
        "channel_config": dict(condition.get("channel_config") or {}),
        "enabled": bool(getattr(rule, "is_active", True)),
        "description": condition.get("description") or "",
        "created_at": getattr(rule, "created_at", None),
        "updated_at": getattr(rule, "updated_at", None),
        "trigger_count": int(getattr(rule, "trigger_count", 0) or 0),
        "last_triggered": getattr(rule, "last_triggered", None),
    }


def load_active_rules() -> list[dict[str, Any]]:
    """
    快捷函数：返回所有 is_active=1 的告警规则（供 AlertScheduler 使用）。
    """
    conn = _db_conn()
    try:
        rows = conn.execute("SELECT * FROM quant_alert_rules WHERE is_active = 1 ORDER BY created_at DESC").fetchall()
        return [_normalize_rule(_serialize_rule_row(row)) for row in rows]
    finally:
        conn.close()
