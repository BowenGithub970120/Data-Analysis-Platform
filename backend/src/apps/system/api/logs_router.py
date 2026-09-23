"""
日志管理 Router
==============
层级：Router 层（依赖注入模式）
业务逻辑委托给 LogsService 层。
"""

from __future__ import annotations

import logging
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Request

from backend.src.apps.monitor.infrastructure.logs_service import LogsService, get_logs_service
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.schemas.logs import (
    LoginLogCreate,
    OnlineUserStatusUpdate,
    OnlineUserUpsert,
    OperationLogCreate,
    SystemLogCreate,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["logs"])
logs_protected_router = APIRouter(prefix="/api/v1", tags=["logs"], dependencies=[Depends(get_current_user)])


@router.get("/logs/health")
def health_check():
    """日志服务健康检查"""
    return {"status": "ok", "service": "logs"}


def _get_client_ip(request: Request) -> str:
    """从请求头获取真实客户端IP"""
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip.strip()
    return ""


# ── 操作日志 ────────────────────────────────────────────────────────────────


@logs_protected_router.get("/operation-logs")
def get_operation_logs(
    current: int = 1,
    size: int = 20,
    user_email: str | None = None,
    module: str | None = None,
    operation_type: str | None = None,
    startTime: str | None = None,
    endTime: str | None = None,
    service: LogsService = Depends(get_logs_service),
):
    """获取操作日志列表。"""
    return service.list_operation_logs(user_email, module, operation_type, startTime, endTime, current, size)


@logs_protected_router.post("/operation-logs")
def create_operation_log(data: OperationLogCreate, service: LogsService = Depends(get_logs_service)):
    """创建操作日志。"""
    return service.create_operation_log(data.model_dump(exclude_none=True))


@logs_protected_router.delete("/operation-logs")
def clear_operation_logs(service: LogsService = Depends(get_logs_service)):
    """清空操作日志。"""
    return service.clear_operation_logs()


# ── 系统日志 ────────────────────────────────────────────────────────────────


@logs_protected_router.get("/system-logs")
def get_system_logs(
    current: int = 1,
    size: int = 20,
    log_level: str | None = None,
    log_type: str | None = None,
    module: str | None = None,
    startTime: str | None = None,
    endTime: str | None = None,
    service: LogsService = Depends(get_logs_service),
):
    """获取系统日志列表。"""
    return service.list_system_logs(log_level, log_type, module, startTime, endTime, current, size)


@logs_protected_router.post("/system-logs")
def create_system_log(data: SystemLogCreate, service: LogsService = Depends(get_logs_service)):
    """创建系统日志。"""
    return service.create_system_log(data.model_dump(exclude_none=True))


@logs_protected_router.delete("/system-logs")
def clear_system_logs(service: LogsService = Depends(get_logs_service)):
    """清空系统日志。"""
    return service.clear_system_logs()


@logs_protected_router.post("/logs/compact")
def compact_logs_database(service: LogsService = Depends(get_logs_service)):
    """压缩日志数据库。"""
    try:
        result = service.vacuum()
        return {"message": "日志数据库压缩完成", **result}
    except sqlite3.OperationalError as exc:
        logger.warning(f"压缩日志数据库失败: {exc}")
        raise HTTPException(status_code=409, detail="日志数据库当前忙碌，稍后重试")  # noqa: B904


# ── 登录日志 ────────────────────────────────────────────────────────────────


@logs_protected_router.get("/login-logs")
def get_login_logs(
    current: int = 1,
    size: int = 20,
    user_email: str | None = None,
    ip_address: str | None = None,
    login_status: str | None = None,
    startTime: str | None = None,
    endTime: str | None = None,
    service: LogsService = Depends(get_logs_service),
):
    """获取登录日志列表。"""
    return service.list_login_logs(user_email, ip_address, login_status, startTime, endTime, current, size)


@logs_protected_router.post("/login-logs")
def create_login_log(data: LoginLogCreate, service: LogsService = Depends(get_logs_service)):
    """创建登录日志。"""
    return service.create_login_log(data.model_dump(exclude_none=True))


@logs_protected_router.delete("/login-logs")
def clear_login_logs(service: LogsService = Depends(get_logs_service)):
    """清空登录日志。"""
    return service.clear_login_logs()


# ── 在线用户 ────────────────────────────────────────────────────────────────


@logs_protected_router.get("/online-users")
def get_online_users(
    current: int = 1,
    size: int = 20,
    user_email: str | None = None,
    status: str | None = None,
    service: LogsService = Depends(get_logs_service),
):
    """获取在线用户列表。"""
    return service.list_online_users(user_email, status, current, size)


@logs_protected_router.post("/online-users", response_model=None)
def upsert_online_user(
    data: OnlineUserUpsert, request: Request = None, service: LogsService = Depends(get_logs_service)
):
    """创建/更新在线用户。"""
    if not data.session_id or not data.session_id.strip():
        return {"data": None, "message": "session_id 为空，已忽略（开发模式 JWT 验证跳过）"}
    ip_address = data.ip_address
    if not ip_address and request:
        ip_address = _get_client_ip(request)
    return service.upsert_online_user(data.model_dump(exclude_none=True), ip_address)


@logs_protected_router.put("/online-users/{session_id}")
def update_online_user_status(
    session_id: str,
    data: OnlineUserStatusUpdate,
    service: LogsService = Depends(get_logs_service),
):
    """更新在线用户状态。"""
    from urllib.parse import unquote

    session_id = unquote(session_id)
    return service.update_online_user_status(session_id, data.model_dump(exclude_none=True))


@logs_protected_router.post("/online-users/{session_id}/offline")
def force_offline(session_id: str, service: LogsService = Depends(get_logs_service)):
    """强制用户下线。"""
    from urllib.parse import unquote

    session_id = unquote(session_id)
    success, changes = service.force_offline(session_id)
    if not success:
        raise HTTPException(status_code=404, detail="用户不存在或已下线")
    return {"message": "用户已强制下线", "changes": changes}


@logs_protected_router.delete("/online-users/cleanup")
def cleanup_offline_users(service: LogsService = Depends(get_logs_service)):
    """清理离线用户。"""
    return service.cleanup_offline_users()
