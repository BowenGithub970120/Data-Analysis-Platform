"""
Market Insight 操作审计日志服务
==============================
记录所有配置变更操作：保存配置、删除版本、上传Excel等。
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)

# 允许的操作类型白名单
VALID_ACTIONS = frozenset(
    {
        "save_runtime_config",
        "save_source_config",
        "save_target_config",
        "save_forecast_version",
        "delete_forecast_version",
        "upload_excel",
        "generate_report",
        "delete_config",
    }
)


def write_audit_log(
    user_id: str,
    action: str,
    *,
    resource_type: str = "",
    resource_id: str = "",
    old_value: dict[str, Any] | None = None,
    new_value: dict[str, Any] | None = None,
    result: str = "success",
    error_message: str = "",
    ip_address: str = "",
) -> None:
    """写入一条审计日志（异步写入，不影响主流程）"""
    if action not in VALID_ACTIONS:
        logger.warning("拒绝写入未知审计操作: %s", action)
        return
    if not user_id:
        logger.warning("审计日志缺少 user_id，跳过写入")
        return

    try:
        from backend.db.engine import get_sync_session
        from backend.db.models.market_insight_audit import MarketInsightAuditLog

        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        old_str = json.dumps(old_value, ensure_ascii=False) if old_value else ""
        new_str = json.dumps(new_value, ensure_ascii=False) if new_value else ""

        with get_sync_session() as session:
            log_entry = MarketInsightAuditLog(
                user_id=str(user_id),
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                old_value=old_str[:2000],  # 截断防爆
                new_value=new_str[:2000],
                result=result,
                error_message=error_message[:500],
                ip_address=ip_address[:45],
                created_at=created_at,
            )
            session.add(log_entry)
    except Exception as _exc:
        # 审计日志写入失败不应影响主流程
        logger.exception("写入审计日志失败: action=%s user=%s", action, user_id)


def get_audit_logs(
    *,
    user_id: str | None = None,
    action: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """查询审计日志"""
    try:
        from backend.db.engine import get_sync_session
        from backend.db.models.market_insight_audit import MarketInsightAuditLog

        with get_sync_session() as session:
            query = session.query(MarketInsightAuditLog)
            if user_id:
                query = query.filter(MarketInsightAuditLog.user_id == user_id)
            if action:
                query = query.filter(MarketInsightAuditLog.action == action)
            query = query.order_by(MarketInsightAuditLog.created_at.desc())
            rows = query.offset(offset).limit(limit).all()
            return [
                {
                    "id": row.id,
                    "user_id": row.user_id,
                    "action": row.action,
                    "resource_type": row.resource_type,
                    "resource_id": row.resource_id,
                    "old_value": row.old_value,
                    "new_value": row.new_value,
                    "result": row.result,
                    "error_message": row.error_message,
                    "ip_address": row.ip_address,
                    "created_at": row.created_at,
                }
                for row in rows
            ]
    except Exception as _exc:
        logger.exception("查询审计日志失败")
        return []
