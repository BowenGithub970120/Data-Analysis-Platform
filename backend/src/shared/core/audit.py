"""业务操作审计日志 — 独立于应用日志的专门审计通道

交付文档《安全设计》§审计要求：对业务关键操作记录
「谁(who) / 何时(when) / 对什么(what) / 结果(result) / 来源IP(from)」，
独立存储、不可与应用日志混流、保留期 ≥1 年（由日志轮转策略保证）。

实现：独立 logger "audit" → logs/audit.log（JSON Lines，一行一条事件）。
接入方式（两行代码）::

    from backend.src.shared.core.audit import audit_from_request, audit_event

    audit_event("crawler.fetch_all.start", user="admin", resource="all",
                result="accepted", ip="1.2.3.4")
    # 或在路由内：
    audit_from_request(request, action="paper.order.create",
                       resource=f"order:{req.biz_req_no}", result="created")

已接入点（2026-09-12 交付差距修复）：
    - crawler fetch-all / fetch 单源启动（routers/.../cattle_global/api/router.py）
    - paper trade 下单（src/apps/trading）
    - 登录成功/失败（core/auth.py 或登录路由）
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.src.shared.core.config import settings

_AUDIT_LOGGER_NAME = "audit"

_AUDIT_ACTIONS: dict[str, str] = {}  # 预留：动作 → 说明 映射（如需白名单校验）


def _get_audit_logger() -> logging.Logger:
    logger = logging.getLogger(_AUDIT_LOGGER_NAME)
    if not logger.handlers:
        # 独立文件通道：logs/audit.log（相对 backend 运行目录）
        log_dir = Path(settings.AUDIT_LOG_DIR)
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
            handler: logging.Handler = logging.FileHandler(log_dir / "audit.log", encoding="utf-8")
        except OSError:
            # 文件系统不可写时降级到 stderr，绝不静默丢事件
            handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False  # 关键：不混入应用日志
    return logger


def audit_event(
    action: str,
    *,
    user: str | None = None,
    resource: str | None = None,
    result: str = "ok",
    ip: str | None = None,
    detail: dict[str, Any] | None = None,
    request_id: str | None = None,
) -> None:
    """写入一条审计事件（JSON Lines）。

    Args:
        action: 动作标识，推荐 `<域>.<对象>.<动作>`，如 `crawler.fetch_all.start`
        user: 操作者（用户名/用户ID；匿名用 "anonymous"）
        resource: 操作对象标识，如 `source=usa` / `order:BIZ20260912001`
        result: 结果（ok / denied / failed / created / deleted ...）
        ip: 来源 IP
        detail: 附加字段（不得放敏感信息：密码/token/密钥）
        request_id: 请求追踪 ID（若上下文有）
    """
    event = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "action": action,
        "user": user or "anonymous",
        "resource": resource,
        "result": result,
        "ip": ip,
        "request_id": request_id,
    }
    if detail:
        event["detail"] = detail
    try:
        _get_audit_logger().info(json.dumps(event, ensure_ascii=False, separators=(",", ":")))
    except Exception:  # noqa: BLE001 — 审计写入失败不得影响主流程
        logging.getLogger(__name__).exception("audit_event write failed")


def audit_from_request(
    request: Any,
    action: str,
    *,
    user: str | None = None,
    resource: str | None = None,
    result: str = "ok",
    detail: dict[str, Any] | None = None,
) -> None:
    """便捷入口：从 FastAPI Request 自动提取 user / ip / request_id。

    user 提取顺序：request.state.user_id（AuthMiddleware 注入）→ 显式参数。
    """
    ip = None
    try:
        forwarded = request.headers.get("X-Forwarded-For")
        ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else None)
    except Exception:  # noqa: BLE001
        ip = None

    request_id = None
    try:
        request_id = request.headers.get("X-Request-ID") or getattr(request.state, "request_id", None)
    except Exception:  # noqa: BLE001
        pass

    state_user = getattr(request.state, "user_id", None) if request is not None else None

    audit_event(
        action,
        user=str(user or state_user or "anonymous"),
        resource=resource,
        result=result,
        ip=ip,
        detail=detail,
        request_id=request_id,
    )
