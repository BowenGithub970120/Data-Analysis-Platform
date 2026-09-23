"""经营分析上下文 - API 控制器"""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm

from ..application.command_handlers import (
    BusinessCommandHandler,
    DraftCommandHandler,
)
from ..application.commands import (
    CreateBusinessRecordCommand,
    DeleteBusinessRecordCommand,
    DeleteDraftCommand,
    SaveDraftCommand,
    UpdateBusinessRecordCommand,
)
from ..application.queries import (
    GetDraftQuery,
    ListBusinessRecordsQuery,
)
from ..application.query_handlers import (
    BusinessQueryHandler,
    DraftQueryHandler,
)
from ..infrastructure.repositories import (
    SQLiteBusinessRecordRepository,
    SQLiteDraftRepository,
)
from .schemas import (
    BusinessRecordCreate,
    BusinessRecordUpdate,
    DraftSave,
)

# 管理员角色白名单
_ADMIN_ROLE_CODES = {"R_SUPER", "R_ADMIN"}


def _is_admin(user: dict[str, Any]) -> bool:
    """判断是否为管理员"""
    app_meta = user.get("app_metadata", {})
    role = app_meta.get("role", "") if isinstance(app_meta, dict) else ""
    if not role:
        role = user.get("role", "") or ""
    return bool(role.strip() in _ADMIN_ROLE_CODES)


def _get_business_repos():
    """获取业务仓储"""
    return (
        SQLiteBusinessRecordRepository(),
        SQLiteDraftRepository(),
    )


# ── 业务记录路由 ──────────────────────────────────────────────────────────────

from backend.src.apps import ROUTER_PREFIX

router = APIRouter(prefix=f"{ROUTER_PREFIX}/business/profit", tags=["利润分析"])


@router.get("/records")
def list_business_records(
    page: int = Query(1),
    pageSize: int = Query(20),
    keyword: str | None = Query(None),
    userId: str | None = Query(None),
    user_id: str | None = Query(None),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取业务记录列表"""
    real_user_id = userId or user_id or _user.get("sub", "")
    is_admin = _is_admin(_user)

    record_repo, _ = _get_business_repos()
    handler = BusinessQueryHandler(record_repo)

    query = ListBusinessRecordsQuery(
        user_id=real_user_id,
        is_admin=is_admin,
        keyword=keyword,
        page=page,
        page_size=pageSize,
    )
    return handler.handle_list(query)


@router.post("/records")
@require_perm("business:business:add")
def create_business_record(
    data: BusinessRecordCreate,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """创建业务记录"""
    user_id = _user.get("sub", "") or data.user_id or data.userId or "unknown"
    email = _user.get("email", "") or data.user_email or data.userEmail or ""
    name = _user.get("name", "") or data.user_name or data.userName or ""
    biz_data = data.business_data or data.businessData or {}

    record_repo, _ = _get_business_repos()
    handler = BusinessCommandHandler(record_repo)

    command = CreateBusinessRecordCommand(
        user_id=user_id,
        user_email=email,
        user_name=name,
        business_data=biz_data,
    )
    return handler.handle_create(command)


@router.put("/records/{record_id}")
@require_perm("business:business:edit")
def update_business_record(
    record_id: int,
    data: BusinessRecordUpdate,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """更新业务记录"""
    user_id = _user.get("sub", "")
    is_admin = _is_admin(_user)

    record_repo, _ = _get_business_repos()

    # 检查记录存在
    record = record_repo.get_record(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="业务记录不存在")

    biz_data = data.business_data or data.businessData or {}
    handler = BusinessCommandHandler(record_repo)

    command = UpdateBusinessRecordCommand(
        record_id=record_id,
        record_user_id=record.user_id,
        request_user_id=user_id,
        is_admin=is_admin,
        business_data=biz_data,
    )
    result = handler.handle_update(command)

    if result.get("code") == 403:
        raise HTTPException(status_code=403, detail=result["error"])
    return result


@router.delete("/records/{record_id}")
@require_perm("business:business:delete")
def delete_business_record(
    record_id: int,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """删除业务记录"""
    user_id = _user.get("sub", "")
    is_admin = _is_admin(_user)

    record_repo, _ = _get_business_repos()

    # 检查记录存在
    record = record_repo.get_record(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="业务记录不存在")

    handler = BusinessCommandHandler(record_repo)

    command = DeleteBusinessRecordCommand(
        record_id=record_id,
        record_user_id=record.user_id,
        request_user_id=user_id,
        is_admin=is_admin,
    )
    result = handler.handle_delete(command)

    if result.get("code") == 403:
        raise HTTPException(status_code=403, detail=result["error"])
    return result


# ── 草稿路由 ───────────────────────────────────────────────────────────────────


@router.get("/draft")
def get_draft(
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取草稿"""
    user_id = _user.get("sub", "")

    _, draft_repo = _get_business_repos()
    handler = DraftQueryHandler(draft_repo)

    query = GetDraftQuery(user_id=user_id)
    return handler.handle_get(query)


@router.post("/draft")
@require_perm("business:draft:save")
def save_draft(
    data: DraftSave,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """保存草稿"""
    user_id = _user.get("sub", "")
    email = _user.get("email", "") or data.user_email or data.userEmail or ""
    draft_data = data.draft_data or data.draftData or data.form_data or data.formData or {}

    _, draft_repo = _get_business_repos()
    handler = DraftCommandHandler(draft_repo)

    command = SaveDraftCommand(
        user_id=user_id,
        email=email,
        draft_data=draft_data,
        current_step=data.current_step,
    )
    return handler.handle_save(command)


@router.delete("/draft")
@require_perm("business:draft:delete")
def delete_draft(
    _user: dict[str, Any] = Depends(get_current_user),
):
    """删除草稿"""
    user_id = _user.get("sub", "")

    _, draft_repo = _get_business_repos()
    handler = DraftCommandHandler(draft_repo)

    command = DeleteDraftCommand(user_id=user_id)
    return handler.handle_delete(command)


# ── 盈亏平衡路由 ───────────────────────────────────────────────────────────────
# ADR-007: 盈亏平衡路由统一收敛到 Legacy performance/break_even_router
# 原因：两套路由前缀相同（/api/v1/break-even）、端点完全对应，属于完全重叠。
# DDD 版本曾通过 _SKIP_ROUTERS 跳过注册，现直接移除定义，消除僵尸代码。
# Legacy 版本使用 Service 层模式，功能完整，无需双轨维护。
# 如需迁移到 DDD，请先制定迁移计划并更新此 ADR。
