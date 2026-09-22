"""
Logs Pydantic Models
====================
Request/Response schemas for Logs API.

层级：Model 层（Pydantic schemas）
"""

from __future__ import annotations

from pydantic import BaseModel

# ── 操作日志 Schemas ────────────────────────────────────────────────────────


class OperationLogCreate(BaseModel):
    """创建操作日志请求"""

    user_email: str | None = None
    user_name: str | None = None
    module: str | None = None
    operation_type: str | None = None
    operation_desc: str | None = None
    request_method: str | None = None
    request_url: str | None = None
    request_params: str | None = None
    response_status: int | None = None
    response_message: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    execution_time: int | None = None


# ── 系统日志 Schemas ────────────────────────────────────────────────────────


class SystemLogCreate(BaseModel):
    """创建系统日志请求"""

    log_level: str | None = None
    log_type: str | None = None
    module: str | None = None
    message: str | None = None
    stack_trace: str | None = None
    request_id: str | None = None
    user_id: str | None = None
    ip_address: str | None = None


# ── 登录日志 Schemas ────────────────────────────────────────────────────────


class LoginLogCreate(BaseModel):
    """创建登录日志请求"""

    user_email: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    login_status: str | None = None
    fail_reason: str | None = None
    login_time: str | None = None


# ── 在线用户 Schemas ────────────────────────────────────────────────────────


class OnlineUserUpsert(BaseModel):
    """创建/更新在线用户请求"""

    id: str | None = None
    user_id: str | None = None
    user_email: str | None = None
    user_name: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    session_id: str | None = None
    status: str | None = "online"
    login_time: str | None = None
    last_active_time: str | None = None


class OnlineUserStatusUpdate(BaseModel):
    """更新在线用户状态请求"""

    user_id: str | None = None
    user_email: str | None = None
    user_name: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    login_time: str | None = None
    last_active_time: str | None = None
    status: str | None = "online"


# ── 字典 Schemas ────────────────────────────────────────────────────────────


class DictTypeCreate(BaseModel):
    """创建字典类型请求"""

    name: str
    code: str
    status: str | None = "1"
    remark: str | None = ""


class DictTypeUpdate(BaseModel):
    """更新字典类型请求"""

    name: str | None = None
    code: str | None = None
    status: str | None = None
    remark: str | None = None


class DictItemCreate(BaseModel):
    """创建字典项请求"""

    typeId: str | None = None
    type_id: str | None = None
    label: str
    value: str
    color: str | None = ""
    sort: int | None = 0
    status: str | None = "1"
    remark: str | None = ""
    i18nScope: str | None = ""
    i18n_scope: str | None = None


class DictItemUpdate(BaseModel):
    """更新字典项请求"""

    label: str | None = None
    value: str | None = None
    color: str | None = None
    sort: int | None = None
    status: str | None = None
    remark: str | None = None
    i18nScope: str | None = None
    i18n_scope: str | None = None


class DictItemBatchDelete(BaseModel):
    """批量删除字典项请求"""

    ids: list[str]
