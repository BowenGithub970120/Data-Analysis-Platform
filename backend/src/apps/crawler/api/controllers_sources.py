"""爬虫领域 - 数据源路由 /api/v1/crawler/sources/*

2026-07-11：_source_repo 提升到父模块 controllers.py，
本模块函数通过 late binding 访问 controllers._source_repo，
确保旧测试（test_src_apps_boost.py）的 mock patch 生效。
"""

from fastapi import APIRouter, Depends, HTTPException

from backend.src.apps import ROUTER_PREFIX
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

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
from . import controllers as _ctrl
from .schemas import DataSourceCreateRequest, DataSourceListResponse, DataSourceUpdateRequest

router = APIRouter(prefix=f"{ROUTER_PREFIX}/crawler", tags=["爬虫管理"], dependencies=[Depends(get_current_user)])


@router.get("/sources", response_model=DataSourceListResponse)
async def list_sources(enabled_only: bool = False):
    """获取数据源列表"""
    query = GetDataSourcesQuery(enabled_only=enabled_only)
    handler = DataSourceQueryHandler(_ctrl._source_repo)
    result = handler.handle_get_sources(query)
    return result


@router.post("/sources", status_code=201)
@require_perm_async("crawler:api:add")
async def create_source(request: DataSourceCreateRequest):
    """创建数据源"""
    command = CreateDataSourceCommand(
        name=request.name,
        url=request.url,
        source_type=request.sourceType,
        enabled=request.enabled,
    )
    handler = DataSourceCommandHandler(_ctrl._source_repo)
    return handler.handle_create(command)


@router.put("/sources/{source_id}")
@require_perm_async("crawler:api:edit")
async def update_source(source_id: int, request: DataSourceUpdateRequest):
    """更新数据源"""
    command = UpdateDataSourceCommand(
        source_id=source_id,
        name=request.name,
        url=request.url,
        source_type=request.sourceType,
        enabled=request.enabled,
    )
    handler = DataSourceCommandHandler(_ctrl._source_repo)
    result = handler.handle_update(command)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "数据源不存在"))
    return result


@router.delete("/sources/{source_id}")
@require_perm_async("crawler:api:delete")
async def delete_source(source_id: int):
    """删除数据源"""
    command = DeleteDataSourceCommand(source_id=source_id)
    handler = DataSourceCommandHandler(_ctrl._source_repo)
    result = handler.handle_delete(command)
    return {"success": result.get("success", False)}


@router.post("/sources/{source_id}/enable")
@require_perm_async("crawler:api:enable")
async def enable_source(source_id: int):
    """启用数据源"""
    command = EnableDataSourceCommand(source_id=source_id)
    handler = DataSourceCommandHandler(_ctrl._source_repo)
    result = handler.handle_enable(command)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "数据源不存在"))
    return result


@router.post("/sources/{source_id}/disable")
@require_perm_async("crawler:api:disable")
async def disable_source(source_id: int):
    """禁用数据源"""
    command = DisableDataSourceCommand(source_id=source_id)
    handler = DataSourceCommandHandler(_ctrl._source_repo)
    result = handler.handle_disable(command)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "数据源不存在"))
    return result
