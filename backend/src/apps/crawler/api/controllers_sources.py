"""爬虫领域 - 数据源路由 /api/v1/crawler/sources/*"""

from fastapi import APIRouter, HTTPException
from backend.core.permissions import require_perm, require_perm_async

from ..application.command_handlers import DataSourceCommandHandler
from ..application.commands import (
    CreateDataSourceCommand,
    DeleteDataSourceCommand,
    DisableDataSourceCommand,
    EnableDataSourceCommand,
    UpdateDataSourceCommand,
)
from ..application.queries import GetDataSourcesQuery
from ..application.query_handlers import DataSourceQueryHandler
from ..infrastructure.repositories import SQLiteDataSourceRepository
from .schemas import DataSourceCreateRequest, DataSourceListResponse, DataSourceUpdateRequest

router = APIRouter(prefix="/api/v1/crawler", tags=["爬虫管理"])

_source_repo = SQLiteDataSourceRepository()


@router.get("/sources", response_model=DataSourceListResponse)
async def list_sources(enabled_only: bool = False):
    """获取数据源列表"""
    query = GetDataSourcesQuery(enabled_only=enabled_only)
    handler = DataSourceQueryHandler(_source_repo)
    result = handler.handle_get_sources(query)
    return result


@router.post("/sources", status_code=201)
@require_perm_async('crawler:api:add')
async def create_source(request: DataSourceCreateRequest):
    """创建数据源"""
    command = CreateDataSourceCommand(
        name=request.name,
        url=request.url,
        source_type=request.sourceType,
        enabled=request.enabled,
    )
    handler = DataSourceCommandHandler(_source_repo)
    return handler.handle_create(command)


@router.put("/sources/{source_id}")
@require_perm_async('crawler:api:edit')
async def update_source(source_id: int, request: DataSourceUpdateRequest):
    """更新数据源"""
    command = UpdateDataSourceCommand(
        source_id=source_id,
        name=request.name,
        url=request.url,
        source_type=request.sourceType,
        enabled=request.enabled,
    )
    handler = DataSourceCommandHandler(_source_repo)
    result = handler.handle_update(command)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "数据源不存在"))
    return result


@router.delete("/sources/{source_id}")
@require_perm_async('crawler:api:delete')
async def delete_source(source_id: int):
    """删除数据源"""
    command = DeleteDataSourceCommand(source_id=source_id)
    handler = DataSourceCommandHandler(_source_repo)
    result = handler.handle_delete(command)
    return {"success": result.get("success", False)}


@router.post("/sources/{source_id}/enable")
@require_perm_async('crawler:api:enable')
async def enable_source(source_id: int):
    """启用数据源"""
    command = EnableDataSourceCommand(source_id=source_id)
    handler = DataSourceCommandHandler(_source_repo)
    result = handler.handle_enable(command)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "数据源不存在"))
    return result


@router.post("/sources/{source_id}/disable")
@require_perm_async('crawler:api:disable')
async def disable_source(source_id: int):
    """禁用数据源"""
    command = DisableDataSourceCommand(source_id=source_id)
    handler = DataSourceCommandHandler(_source_repo)
    result = handler.handle_disable(command)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "数据源不存在"))
    return result
