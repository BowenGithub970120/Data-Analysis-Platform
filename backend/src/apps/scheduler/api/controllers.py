"""调度器上下文 - API 控制器"""

import logging
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.core.auth import get_current_user
from backend.core.permissions import require_perm_async

if TYPE_CHECKING:
    from ..application.services import SchedulerService

logger = logging.getLogger(__name__)

from backend.src.apps import ROUTER_PREFIX

router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/scheduler", tags=["定时任务调度器"], dependencies=[Depends(get_current_user)]
)


# ─── Schemas ─────────────────────────────────────────────────────────────────


class TaskCreateSchema(BaseModel):
    """创建任务请求"""

    name: str = Field(..., description="任务名称")
    func_name: str = Field(..., description="函数名")
    cron_expression: str = Field(..., description="Cron 表达式")
    args: str | None = Field(None, description="位置参数 JSON")
    kwargs: dict | None = Field(None, description="关键字参数")
    enabled: bool = Field(True, description="是否启用")
    max_instances: int = Field(1, description="最大实例数")
    misfire_grace_time: int | None = Field(None, description="错过触发时间容忍秒数")
    description: str | None = Field(None, description="任务描述")


class TaskUpdateSchema(BaseModel):
    """更新任务请求"""

    name: str | None = None
    cron_expression: str | None = None
    args: str | None = None
    kwargs: dict | None = None
    enabled: bool | None = None
    max_instances: int | None = None
    misfire_grace_time: int | None = None
    description: str | None = None


class TaskResponse(BaseModel):
    """任务响应"""

    id: str
    name: str
    func_name: str
    cron_expression: str
    args: str | None = None
    kwargs: dict | None = None
    enabled: bool
    max_instances: int
    misfire_grace_time: int | None = None
    next_run_time: str | None = None
    last_run_time: str | None = None
    status: str
    description: str | None = None
    created_at: str
    updated_at: str


class TaskLogResponse(BaseModel):
    """任务日志响应"""

    id: str
    task_id: str
    task_name: str
    status: str
    started_at: str
    finished_at: str | None = None
    duration_ms: int | None = None
    error_message: str | None = None
    result: str | None = None


class SchedulerStatusResponse(BaseModel):
    """调度器状态响应"""

    status: str  # running, stopped, paused
    task_count: int
    running_tasks: int
    pending_tasks: int


# ─── 全局单例服务（lifespan 管理生命周期）───────────────────────────────────────

_scheduler_service_singleton: "SchedulerService | None" = None


def _get_service() -> "SchedulerService":
    """
    获取调度器服务单例。

    - 优先使用 app.state 中 lifespan 初始化的 engine。
    - fallback 到自行初始化（无 lifespan 环境，如测试）。
    """
    global _scheduler_service_singleton

    if _scheduler_service_singleton is not None:
        return _scheduler_service_singleton

    from ..application.services import SchedulerService
    from ..infrastructure.repositories import (
        InMemoryTaskLogRepository,
        SQLiteTaskRepository,
    )
    from ..infrastructure.scheduler_engine import APSchedulerEngine

    task_repo = SQLiteTaskRepository()
    log_repo = InMemoryTaskLogRepository()

    # 尝试获取 lifespan 中初始化的 engine
    engine = APSchedulerEngine.get_instance()

    service = SchedulerService(task_repo, log_repo)

    if engine is not None:
        service.set_engine(engine)

    _scheduler_service_singleton = service
    return service


# ─── 端点 ───────────────────────────────────────────────────────────────────


@router.get("/tasks", response_model=list[TaskResponse])
async def list_tasks():
    """获取任务列表"""
    service = _get_service()
    tasks = service.list_tasks()
    return tasks


@router.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(task_id: str):
    """获取单个任务"""
    service = _get_service()
    task = service.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


@router.post("/tasks", response_model=TaskResponse)
@require_perm_async("scheduler:api:add")
async def create_task(request: TaskCreateSchema):
    """创建任务"""
    service = _get_service()
    try:
        task = service.create_task(
            name=request.name,
            func_name=request.func_name,
            cron_expression=request.cron_expression,
            args=request.args,
            kwargs=request.kwargs,
            enabled=request.enabled,
            max_instances=request.max_instances,
            misfire_grace_time=request.misfire_grace_time,
            description=request.description,
        )
        return task
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post("/tasks/{task_id}", response_model=TaskResponse)
@require_perm_async("scheduler:api:edit")
async def update_task(task_id: str, request: TaskUpdateSchema):
    """更新任务"""
    service = _get_service()
    task = service.update_task(
        task_id,
        name=request.name,
        cron_expression=request.cron_expression,
        args=request.args,
        kwargs=request.kwargs,
        enabled=request.enabled,
        max_instances=request.max_instances,
        misfire_grace_time=request.misfire_grace_time,
        description=request.description,
    )
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


@router.delete("/tasks/{task_id}")
@require_perm_async("scheduler:api:delete")
async def delete_task(task_id: str):
    """删除任务"""
    service = _get_service()
    success = service.delete_task(task_id)
    if not success:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"success": True, "data": {"deleted": True, "id": task_id}}


@router.post("/tasks/{task_id}/start")
@require_perm_async("scheduler:api:start")
async def start_task(task_id: str):
    """启动任务"""
    service = _get_service()
    success = service.start_task(task_id)
    if not success:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"success": True, "message": "任务已启动"}


@router.post("/tasks/{task_id}/stop")
@require_perm_async("scheduler:api:stop")
async def stop_task(task_id: str):
    """停止任务"""
    service = _get_service()
    success = service.stop_task(task_id)
    if not success:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"success": True, "message": "任务已停止"}


@router.post("/tasks/{task_id}/pause")
@require_perm_async("scheduler:api:pause")
async def pause_task(task_id: str):
    """暂停任务"""
    service = _get_service()
    success = service.pause_task(task_id)
    if not success:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"success": True, "message": "任务已暂停"}


@router.post("/tasks/{task_id}/resume")
@require_perm_async("scheduler:api:resume")
async def resume_task(task_id: str):
    """恢复任务"""
    service = _get_service()
    success = service.resume_task(task_id)
    if not success:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"success": True, "message": "任务已恢复"}


@router.post("/tasks/{task_id}/run")
@require_perm_async("scheduler:api:run")
async def run_task_now(task_id: str):
    """立即执行任务"""
    service = _get_service()
    success = service.run_task_now(task_id)
    if not success:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"success": True, "message": "任务已触发执行"}


@router.get("/tasks/{task_id}/logs", response_model=list[TaskLogResponse])
async def get_task_logs(
    task_id: str, limit: int = Query(50, description="返回条数"), offset: int = Query(0, description="偏移量")
):
    """获取任务日志"""
    service = _get_service()
    logs = service.get_task_logs(task_id, limit, offset)
    return logs


@router.get("/logs", response_model=list[TaskLogResponse])
async def get_recent_logs(limit: int = Query(100, description="返回条数")):
    """获取最近日志"""
    service = _get_service()
    logs = service.get_recent_logs(limit)
    return logs


@router.get("/status", response_model=SchedulerStatusResponse)
async def get_scheduler_status():
    """获取调度器状态"""
    from ..infrastructure.scheduler_engine import APSchedulerEngine

    engine = APSchedulerEngine.get_instance()
    status = {
        "status": "running" if engine.is_running() else "stopped",
        "task_count": len(engine.get_jobs()) if engine.is_running() else 0,
        "running_tasks": 0,
        "pending_tasks": len(engine.get_jobs()) if engine.is_running() else 0,
    }
    return SchedulerStatusResponse(**status)


@router.post("/start")
@require_perm_async("scheduler:api:start")
async def start_scheduler():
    """启动调度器"""
    from ..infrastructure.scheduler_engine import APSchedulerEngine

    engine = APSchedulerEngine.get_instance()
    engine.start()
    return {"success": True, "message": "调度器已启动"}


@router.post("/stop")
@require_perm_async("scheduler:api:stop")
async def stop_scheduler():
    """停止调度器"""
    from ..infrastructure.scheduler_engine import APSchedulerEngine

    engine = APSchedulerEngine.get_instance()
    engine.shutdown(wait=True)
    return {"success": True, "message": "调度器已停止"}


@router.get("/functions")
async def get_available_functions():
    """获取可用的任务函数列表"""
    # 返回预定义的一些示例函数
    return {
        "functions": [
            {"name": "cleanup_old_data", "module": "backend.tasks", "description": "清理过期数据"},
            {"name": "send_daily_report", "module": "backend.tasks", "description": "发送日报"},
            {"name": "sync_external_data", "module": "backend.tasks", "description": "同步外部数据"},
            {"name": "backup_database", "module": "backend.tasks", "description": "数据库备份"},
            {"name": "health_check", "module": "backend.tasks", "description": "健康检查"},
        ]
    }
