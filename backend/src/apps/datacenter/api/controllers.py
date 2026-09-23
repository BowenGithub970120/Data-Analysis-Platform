"""数据中心上下文 - API 控制器"""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm

from ..application.command_handlers import (
    DataSourceCommandHandler,
    DataTableCommandHandler,
    SyncTaskCommandHandler,
)
from ..application.commands import (
    ActivateDataSourceCommand,
    CompleteSyncTaskCommand,
    CreateDataSourceCommand,
    CreateDataTableCommand,
    CreateSyncTaskCommand,
    DeactivateDataSourceCommand,
    DeleteDataSourceCommand,
    DeleteDataTableCommand,
    DeleteSyncTaskCommand,
    FailSyncTaskCommand,
    StartSyncTaskCommand,
    UpdateDataSourceCommand,
    UpdateDataTableCommand,
    UpdateSyncTaskCommand,
)
from ..application.queries import (
    GetDataSourceQuery,
    GetDataTableQuery,
    GetSyncTaskQuery,
    GetSyncTaskStatsQuery,
    ListDataSourcesQuery,
    ListDataTablesQuery,
    ListSyncTasksQuery,
)
from ..application.query_handlers import (
    DataSourceQueryHandler,
    DataTableQueryHandler,
    SyncTaskQueryHandler,
)
from ..infrastructure.repositories import (
    SQLiteDataSourceRepository,
    SQLiteDataSyncTaskRepository,
    SQLiteDataTableRepository,
)
from .schemas import (
    DataSourceCreate,
    DataSourceUpdate,
    DataTableCreate,
    DataTableUpdate,
    SyncTaskCreate,
    SyncTaskUpdate,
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


def _get_source_repos():
    """获取数据源仓储"""
    return SQLiteDataSourceRepository()


def _get_table_repos():
    """获取数据表仓储"""
    return SQLiteDataTableRepository()


def _get_task_repos():
    """获取同步任务仓储"""
    return SQLiteDataSyncTaskRepository()


# ── 数据源路由 ──────────────────────────────────────────────────────────────

from backend.src.apps import ROUTER_PREFIX

router = APIRouter(prefix=f"{ROUTER_PREFIX}/datacenter", tags=["数据中心"])


@router.get("/sources")
def list_data_sources(
    page: int = Query(1),
    pageSize: int = Query(20),
    keyword: str | None = Query(None),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取数据源列表"""
    user_id = _user.get("sub", "")
    is_admin = _is_admin(_user)

    source_repo = _get_source_repos()
    handler = DataSourceQueryHandler(source_repo)

    query = ListDataSourcesQuery(
        owner_id=user_id,
        is_admin=is_admin,
        keyword=keyword,
        page=page,
        page_size=pageSize,
    )
    return handler.handle_list(query)


@router.post("/sources")
@require_perm("datacenter:api:add")
def create_data_source(
    data: DataSourceCreate,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """创建数据源"""
    user_id = _user.get("sub", "")

    source_repo = _get_source_repos()
    handler = DataSourceCommandHandler(source_repo)

    command = CreateDataSourceCommand(
        owner_id=user_id,
        name=data.name,
        type=data.type,
        config=data.config,
        description=data.description,
    )
    result = handler.handle_create(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@router.get("/sources/{source_id}")
def get_data_source(
    source_id: str,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取单个数据源"""
    source_repo = _get_source_repos()
    handler = DataSourceQueryHandler(source_repo)

    query = GetDataSourceQuery(source_id=source_id)
    result = handler.handle_get(query)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail="数据源不存在")
    return result


@router.put("/sources/{source_id}")
@require_perm("datacenter:api:edit")
def update_data_source(
    source_id: str,
    data: DataSourceUpdate,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """更新数据源"""
    user_id = _user.get("sub", "")
    is_admin = _is_admin(_user)

    source_repo = _get_source_repos()

    # 检查数据源存在
    source = source_repo.get_source(source_id)
    if not source:
        raise HTTPException(status_code=404, detail="数据源不存在")

    handler = DataSourceCommandHandler(source_repo)

    command = UpdateDataSourceCommand(
        source_id=source_id,
        owner_id=source.owner_id if hasattr(source, "owner_id") else "",
        request_user_id=user_id,
        is_admin=is_admin,
        name=data.name,
        type=data.type,
        config=data.config,
        description=data.description,
        is_active=data.isActive,
    )
    result = handler.handle_update(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@router.delete("/sources/{source_id}")
@require_perm("datacenter:api:delete")
def delete_data_source(
    source_id: str,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """删除数据源"""
    user_id = _user.get("sub", "")
    is_admin = _is_admin(_user)

    source_repo = _get_source_repos()

    # 检查数据源存在
    source = source_repo.get_source(source_id)
    if not source:
        raise HTTPException(status_code=404, detail="数据源不存在")

    handler = DataSourceCommandHandler(source_repo)

    command = DeleteDataSourceCommand(
        source_id=source_id,
        owner_id=source.owner_id if hasattr(source, "owner_id") else "",
        request_user_id=user_id,
        is_admin=is_admin,
    )
    result = handler.handle_delete(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@router.post("/sources/{source_id}/activate")
@require_perm("datacenter:api:activate")
def activate_data_source(
    source_id: str,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """激活数据源"""
    source_repo = _get_source_repos()
    handler = DataSourceCommandHandler(source_repo)

    command = ActivateDataSourceCommand(
        source_id=source_id,
        request_user_id=_user.get("sub", ""),
    )
    result = handler.handle_activate(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@router.post("/sources/{source_id}/deactivate")
@require_perm("datacenter:api:deactivate")
def deactivate_data_source(
    source_id: str,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """停用数据源"""
    source_repo = _get_source_repos()
    handler = DataSourceCommandHandler(source_repo)

    command = DeactivateDataSourceCommand(
        source_id=source_id,
        request_user_id=_user.get("sub", ""),
    )
    result = handler.handle_deactivate(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


# ── 数据表路由 ──────────────────────────────────────────────────────────────


@router.get("/sources/{source_id}/tables")
def list_data_tables(
    source_id: str,
    page: int = Query(1),
    pageSize: int = Query(20),
    keyword: str | None = Query(None),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取数据表列表"""
    table_repo = _get_table_repos()
    handler = DataTableQueryHandler(table_repo)

    query = ListDataTablesQuery(
        source_id=source_id,
        keyword=keyword,
        page=page,
        page_size=pageSize,
    )
    return handler.handle_list(query)


@router.post("/sources/{source_id}/tables")
@require_perm("datacenter:api:add")
def create_data_table(
    source_id: str,
    data: DataTableCreate,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """创建数据表记录"""
    table_repo = _get_table_repos()
    handler = DataTableCommandHandler(table_repo)

    command = CreateDataTableCommand(
        source_id=source_id,
        name=data.name,
        schema_name=data.schemaName,
        columns=data.columns,
        row_count=data.rowCount,
        size_bytes=data.sizeBytes,
    )
    return handler.handle_create(command)


@router.get("/tables/{table_id}")
def get_data_table(
    table_id: str,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取单个数据表"""
    table_repo = _get_table_repos()
    handler = DataTableQueryHandler(table_repo)

    query = GetDataTableQuery(table_id=table_id)
    result = handler.handle_get(query)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail="数据表不存在")
    return result


@router.put("/tables/{table_id}")
@require_perm("datacenter:api:edit")
def update_data_table(
    table_id: str,
    data: DataTableUpdate,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """更新数据表"""
    table_repo = _get_table_repos()
    handler = DataTableCommandHandler(table_repo)

    command = UpdateDataTableCommand(
        table_id=table_id,
        columns=data.columns,
        row_count=data.rowCount,
        size_bytes=data.sizeBytes,
        status=data.status,
    )
    result = handler.handle_update(command)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail="数据表不存在")
    return result


@router.delete("/tables/{table_id}")
@require_perm("datacenter:api:delete")
def delete_data_table(
    table_id: str,
    source_id: str | None = Query(None),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """删除数据表记录"""
    table_repo = _get_table_repos()
    handler = DataTableCommandHandler(table_repo)

    command = DeleteDataTableCommand(
        table_id=table_id,
        source_id=source_id or "",
    )
    result = handler.handle_delete(command)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail="数据表不存在")
    return result


# ── 同步任务路由 ────────────────────────────────────────────────────────────


@router.get("/tasks")
def list_sync_tasks(
    sourceId: str | None = Query(None),
    status: str | None = Query(None),
    page: int = Query(1),
    pageSize: int = Query(20),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取同步任务列表"""
    task_repo = _get_task_repos()
    handler = SyncTaskQueryHandler(task_repo)

    query = ListSyncTasksQuery(
        source_id=sourceId,
        status=status,
        page=page,
        page_size=pageSize,
    )
    return handler.handle_list(query)


@router.post("/tasks")
@require_perm("datacenter:api:add")
def create_sync_task(
    data: SyncTaskCreate,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """创建同步任务"""
    task_repo = _get_task_repos()
    handler = SyncTaskCommandHandler(task_repo)

    command = CreateSyncTaskCommand(
        source_id=data.sourceId,
        table_name=data.tableName,
        sync_config=data.syncConfig,
    )
    return handler.handle_create(command)


@router.get("/tasks/{task_id}")
def get_sync_task(
    task_id: str,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取单个同步任务"""
    task_repo = _get_task_repos()
    handler = SyncTaskQueryHandler(task_repo)

    query = GetSyncTaskQuery(task_id=task_id)
    result = handler.handle_get(query)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail="同步任务不存在")
    return result


@router.put("/tasks/{task_id}")
@require_perm("datacenter:api:edit")
def update_sync_task(
    task_id: str,
    data: SyncTaskUpdate,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """更新同步任务"""
    task_repo = _get_task_repos()
    handler = SyncTaskCommandHandler(task_repo)

    command = UpdateSyncTaskCommand(
        task_id=task_id,
        status=data.status,
        records_synced=data.recordsSynced,
        error_message=data.errorMessage,
        start_time=data.startTime,
        end_time=data.endTime,
    )
    result = handler.handle_update(command)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail="同步任务不存在")
    return result


@router.post("/tasks/{task_id}/start")
@require_perm("datacenter:api:start")
def start_sync_task(
    task_id: str,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """开始同步任务"""
    task_repo = _get_task_repos()
    handler = SyncTaskCommandHandler(task_repo)

    command = StartSyncTaskCommand(task_id=task_id)
    result = handler.handle_start(command)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail="同步任务不存在")
    return result


@router.post("/tasks/{task_id}/complete")
@require_perm("datacenter:api:complete")
def complete_sync_task(
    task_id: str,
    recordsSynced: int = 0,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """完成同步任务"""
    task_repo = _get_task_repos()
    handler = SyncTaskCommandHandler(task_repo)

    command = CompleteSyncTaskCommand(
        task_id=task_id,
        records_synced=recordsSynced,
    )
    result = handler.handle_complete(command)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail="同步任务不存在")
    return result


@router.post("/tasks/{task_id}/fail")
@require_perm("datacenter:api:fail")
def fail_sync_task(
    task_id: str,
    errorMessage: str = "",
    _user: dict[str, Any] = Depends(get_current_user),
):
    """标记同步任务失败"""
    task_repo = _get_task_repos()
    handler = SyncTaskCommandHandler(task_repo)

    command = FailSyncTaskCommand(
        task_id=task_id,
        error_message=errorMessage,
    )
    result = handler.handle_fail(command)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail="同步任务不存在")
    return result


@router.delete("/tasks/{task_id}")
@require_perm("datacenter:api:delete")
def delete_sync_task(
    task_id: str,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """删除同步任务"""
    task_repo = _get_task_repos()
    handler = SyncTaskCommandHandler(task_repo)

    command = DeleteSyncTaskCommand(task_id=task_id)
    result = handler.handle_delete(command)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail="同步任务不存在")
    return result


@router.get("/tasks/running")
def get_running_tasks(
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取正在运行的任务"""
    task_repo = _get_task_repos()
    handler = SyncTaskQueryHandler(task_repo)

    return handler.handle_get_running_tasks()


@router.get("/tasks/stats")
def get_sync_task_stats(
    sourceId: str | None = Query(None),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取同步任务统计"""
    task_repo = _get_task_repos()
    handler = SyncTaskQueryHandler(task_repo)

    query = GetSyncTaskStatsQuery(source_id=sourceId)
    return handler.handle_get_stats(query)
