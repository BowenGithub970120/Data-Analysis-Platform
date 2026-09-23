"""爬虫领域 - 爬取任务路由 /api/v1/crawler/tasks/*

2026-07-11：_task_repo 提升到父模块 controllers.py，
本模块函数通过 late binding 访问 controllers._task_repo，
确保旧测试（test_src_apps_boost.py）的 mock patch 生效。
"""

from fastapi import APIRouter, Depends, HTTPException

from backend.src.apps import ROUTER_PREFIX
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

from ..application.command_handlers import CrawlTaskCommandHandler
from ..application.commands import (
    CreateCrawlTaskCommand,
    DeleteCrawlTaskCommand,
    UpdateCrawlTaskStatusCommand,
)
from ..application.queries import GetCrawlTasksQuery
from ..application.query_handlers import CrawlTaskQueryHandler
from . import controllers as _ctrl
from .schemas import CrawlTaskCreateRequest, CrawlTaskListResponse, CrawlTaskStatusUpdateRequest

router = APIRouter(prefix=f"{ROUTER_PREFIX}/crawler", tags=["爬虫管理"], dependencies=[Depends(get_current_user)])


@router.get("/tasks", response_model=CrawlTaskListResponse)
async def get_tasks(status: str | None = None):
    """获取任务列表"""
    query = GetCrawlTasksQuery(status=status)
    handler = CrawlTaskQueryHandler(_ctrl._task_repo)
    result = handler.handle_get_tasks(query)
    return result


@router.post("/tasks", status_code=201)
@require_perm_async("crawler:api:add")
async def create_task(request: CrawlTaskCreateRequest):
    """创建任务"""
    command = CreateCrawlTaskCommand(
        name=request.name,
        source=request.source,
        config=request.config,
    )
    handler = CrawlTaskCommandHandler(_ctrl._task_repo)
    return handler.handle_create(command)


@router.put("/tasks/{task_id}/status")
@require_perm_async("crawler:api:edit")
async def update_task_status(task_id: int, request: CrawlTaskStatusUpdateRequest):
    """更新任务状态"""
    command = UpdateCrawlTaskStatusCommand(
        task_id=task_id,
        status=request.status,
        error=request.error,
    )
    handler = CrawlTaskCommandHandler(_ctrl._task_repo)
    result = handler.handle_update_status(command)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "任务不存在"))
    return result


@router.delete("/tasks/{task_id}")
@require_perm_async("crawler:api:delete")
async def delete_task(task_id: int):
    """删除任务"""
    command = DeleteCrawlTaskCommand(task_id=task_id)
    handler = CrawlTaskCommandHandler(_ctrl._task_repo)
    result = handler.handle_delete(command)
    return {"success": result.get("success", False)}
