"""
工作流 API 路由
================

所有接口挂载于 /api/workflow/*
认证：使用 get_current_user 依赖注入。
业务逻辑通过 application 层 handler（Depends 注入）委托给 infrastructure.workflow_service。

路由注册顺序（CRITICAL，FastAPI 按注册顺序匹配）：
1. /nodes, /nodes/{node_name} — 节点注册
2. /list — 列表
3. /templates — 模板列表（必须在 /{workflow_id} 之前）
4. /queue/status — 队列状态（必须在 /{workflow_id} 之前）
5. /run/{run_id}/logs — 日志（必须在 /run/{run_id}/progress 之前）
6. /run/{run_id}/cancel — 取消（必须在 /run/{run_id}/progress 之前）
7. /run/{run_id}/progress — SSE 进度推送
8. /run/{run_id} — 运行状态
9. /{workflow_id}/validate — 校验
10. /{workflow_id}/copy — 复制
11. /{workflow_id}/template — 保存为模板
12. /{workflow_id}/runs — 运行历史
13. /{workflow_id}/run — 运行
14. /{workflow_id} — CRUD
"""

import asyncio
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from backend.src.apps import ROUTER_PREFIX
from backend.src.apps.workflow.application.command_handlers import WorkflowCommandHandler
from backend.src.apps.workflow.application.dependencies import get_command_handler, get_query_handler
from backend.src.apps.workflow.application.query_handlers import WorkflowQueryHandler
from backend.src.shared.common.sse import SSEStreamManager, create_sse_stream_response, format_sse_event
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.helpers import extract_user_id as _user_id

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{ROUTER_PREFIX}/workflow", tags=["工作流"], dependencies=[Depends(get_current_user)])

# 工作流进度通道：run_id -> asyncio.Queue
_progress_channels: dict[str, asyncio.Queue] = {}

# SSE 流任务管理器（用于 SSE 连接的取消管理）
_sse_manager = SSEStreamManager()


# ══════════════════════════════════════════════════════════════════════
# 1. 创建工作流
# ══════════════════════════════════════════════════════════════════════


@router.post("")
async def create_workflow(
    request: Request,
    payload: dict = None,
    command_handler: WorkflowCommandHandler = Depends(get_command_handler),
):
    """创建工作流"""
    uid = _user_id(request)
    if payload is None:
        payload = {}
    return await command_handler.create_workflow_raw(uid, payload)


# ══════════════════════════════════════════════════════════════════════
# 2. 固定路径（必须在 /{workflow_id} 通配路由之前）
# ══════════════════════════════════════════════════════════════════════


@router.get("/list")
async def list_workflows(
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    query_handler: WorkflowQueryHandler = Depends(get_query_handler),
):
    """列出用户的工作流"""
    uid = _user_id(request)
    return await query_handler.list_workflows(uid, limit, offset)


# ── 节点注册 ──────────────────────────────────────────────────────────


@router.get("/nodes")
async def list_nodes(
    query_handler: WorkflowQueryHandler = Depends(get_query_handler),
):
    """列出所有已注册的工作流节点"""
    return await query_handler.list_registered_nodes()


@router.get("/nodes/{node_name}")
async def get_node_detail(
    node_name: str,
    query_handler: WorkflowQueryHandler = Depends(get_query_handler),
):
    """获取节点详情（含 input/output JSON Schema）"""
    return await query_handler.get_node_schema(node_name)


# ── 模板（N5）───────────────────────────────────────────────────────


@router.get("/templates")
async def list_templates(
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    query_handler: WorkflowQueryHandler = Depends(get_query_handler),
):
    """列出用户的模板工作流"""
    uid = _user_id(request)
    return await query_handler.list_templates(uid, limit, offset)


# ── 执行队列状态（N7）──────────────────────────────────────────────


@router.get("/queue/status")
async def get_queue_status(
    request: Request,
    query_handler: WorkflowQueryHandler = Depends(get_query_handler),
):
    """获取执行队列状态"""
    uid = _user_id(request)
    return await query_handler.get_queue_status(uid)


# ══════════════════════════════════════════════════════════════════════
# 3. 运行相关端点（/run/{run_id}/... 固定路径优先于 progress）
# ══════════════════════════════════════════════════════════════════════


@router.get("/run/{run_id}/logs")
async def get_workflow_logs(
    request: Request,
    run_id: str,
    level: str | None = Query(None),
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    query_handler: WorkflowQueryHandler = Depends(get_query_handler),
):
    """获取工作流运行日志（N1）

    支持 level 过滤（DEBUG/INFO/WARNING/ERROR），按时间 ASC 排序。
    """
    uid = _user_id(request)
    return await query_handler.list_workflow_logs(uid, run_id, level, limit, offset)


@router.post("/run/{run_id}/cancel")
async def cancel_workflow_run(
    request: Request,
    run_id: str,
    command_handler: WorkflowCommandHandler = Depends(get_command_handler),
):
    """取消工作流运行

    只有 running 或 queued 状态的工作流可取消，且只能取消自己的。
    """
    uid = _user_id(request)
    return await command_handler.cancel_workflow_run(uid, run_id)


@router.get("/run/{run_id}/progress")
async def workflow_progress(
    run_id: str,
    query_handler: WorkflowQueryHandler = Depends(get_query_handler),
):
    """SSE 端点：工作流执行进度实时推送

    事件格式：event: workflow_progress\\ndata: {json}\\n\\n
    工作流完成/失败/取消后自动关闭 SSE 连接。
    """
    # 通过 Application 层查询运行状态（避免 Router 直接操作 ORM）
    run_info = await query_handler.get_run_status_simple(run_id)
    if run_info is None:
        raise HTTPException(status_code=404, detail="运行记录不存在")
    run_status = run_info["status"]

    async def event_generator():
        # 注册 SSE 流任务（支持取消管理）
        _sse_manager.register(run_id)

        try:
            queue = _progress_channels.get(run_id)

            if queue is None:
                # 没有进度通道，根据运行状态决定行为
                if run_status in ("completed", "failed", "cancelled"):
                    # 工作流已结束，直接发送终端事件
                    from datetime import datetime

                    event_name = "workflow_complete" if run_status == "completed" else "workflow_failed"
                    event_data: dict = {
                        "event": event_name,
                        "run_id": run_id,
                        "status": run_status,
                        "timestamp": datetime.now().isoformat(),
                    }
                    if run_status == "cancelled":
                        event_data["reason"] = "cancelled"
                    yield format_sse_event(event_data, event="workflow_progress")
                    return
                else:
                    # 工作流还在排队/运行中但通道不存在，创建一个等待
                    queue = asyncio.Queue()
                    _progress_channels[run_id] = queue

            try:
                while True:
                    # 检查 SSE 流是否被取消
                    _sse_manager.assert_not_cancelled(run_id)

                    try:
                        event = await asyncio.wait_for(queue.get(), timeout=30.0)
                    except asyncio.TimeoutError:
                        # 发送心跳，防止连接超时
                        yield format_sse_event(
                            {"event": "heartbeat", "run_id": run_id},
                            event="workflow_progress",
                        )
                        continue

                    yield format_sse_event(event, event="workflow_progress")

                    # 终端事件，关闭连接
                    if event.get("event") in ("workflow_complete", "workflow_failed"):
                        break
            finally:
                # 清理进度通道
                _progress_channels.pop(run_id, None)
        finally:
            # 清理 SSE 流任务
            _sse_manager.cleanup(run_id)

    return create_sse_stream_response(event_generator())


@router.get("/run/{run_id}")
async def get_run_status(
    request: Request,
    run_id: str,
    query_handler: WorkflowQueryHandler = Depends(get_query_handler),
):
    """获取工作流运行状态"""
    uid = _user_id(request)
    return await query_handler.get_run_status(uid, run_id)


# ══════════════════════════════════════════════════════════════════════
# 4. 工作流 CRUD + 子路由（/{workflow_id}/...）
# ══════════════════════════════════════════════════════════════════════


@router.get("/{workflow_id}")
async def get_workflow(
    request: Request,
    workflow_id: str,
    query_handler: WorkflowQueryHandler = Depends(get_query_handler),
):
    """获取工作流详情"""
    uid = _user_id(request)
    return await query_handler.get_workflow(uid, workflow_id)


@router.put("/{workflow_id}")
async def update_workflow(
    request: Request,
    workflow_id: str,
    payload: dict = None,
    command_handler: WorkflowCommandHandler = Depends(get_command_handler),
):
    """更新工作流"""
    uid = _user_id(request)
    if payload is None:
        payload = {}
    return await command_handler.update_workflow(uid, workflow_id, payload)


@router.delete("/{workflow_id}")
async def delete_workflow(
    request: Request,
    workflow_id: str,
    command_handler: WorkflowCommandHandler = Depends(get_command_handler),
):
    """删除工作流"""
    uid = _user_id(request)
    return await command_handler.delete_workflow(uid, workflow_id)


@router.post("/{workflow_id}/validate")
async def validate_workflow(
    request: Request,
    workflow_id: str,
    command_handler: WorkflowCommandHandler = Depends(get_command_handler),
):
    """校验工作流配置是否合法（N2）

    返回 {valid: bool, errors: [...], warnings: [...]}。
    """
    uid = _user_id(request)
    return await command_handler.validate_workflow(uid, workflow_id)


@router.post("/{workflow_id}/copy")
async def copy_workflow(
    request: Request,
    workflow_id: str,
    payload: dict = None,
    command_handler: WorkflowCommandHandler = Depends(get_command_handler),
):
    """复制工作流（N5）

    可选 payload.name 指定新名称，默认 "{原名} - 副本"。
    """
    uid = _user_id(request)
    new_name = payload.get("name") if payload else None
    return await command_handler.copy_workflow(uid, workflow_id, new_name)


@router.post("/{workflow_id}/template")
async def save_as_template(
    request: Request,
    workflow_id: str,
    payload: dict = None,
    command_handler: WorkflowCommandHandler = Depends(get_command_handler),
):
    """将工作流保存为模板（N5）

    payload.name: 模板名称
    payload.description: 模板描述
    """
    uid = _user_id(request)
    name = payload.get("name", "") if payload else ""
    desc = payload.get("description") if payload else None
    return await command_handler.save_as_template(uid, workflow_id, name, desc)


@router.get("/{workflow_id}/runs")
async def list_workflow_runs(
    request: Request,
    workflow_id: str,
    limit: int = Query(20, ge=1, le=200),
    offset: int = Query(0, ge=0),
    query_handler: WorkflowQueryHandler = Depends(get_query_handler),
):
    """获取工作流的运行历史列表（按 started_at DESC 排序）"""
    uid = _user_id(request)
    return await query_handler.list_workflow_runs(uid, workflow_id, limit, offset)


@router.post("/{workflow_id}/run")
async def run_workflow(
    request: Request,
    workflow_id: str,
    command_handler: WorkflowCommandHandler = Depends(get_command_handler),
):
    """运行工作流

    启动工作流异步执行，立即返回 run_id。
    客户端可通过 GET /workflow/run/{run_id}/progress 订阅 SSE 进度推送。
    """
    uid = _user_id(request)

    # 预生成 run_id
    run_id = uuid.uuid4().hex

    # 创建进度通道
    queue: asyncio.Queue = asyncio.Queue()
    _progress_channels[run_id] = queue

    # 创建进度回调（从同步执行器线程安全地推入 asyncio.Queue）
    loop = asyncio.get_running_loop()

    def on_progress(event: dict) -> None:
        """进度回调：将事件推入对应 run_id 的 asyncio.Queue"""
        loop.call_soon_threadsafe(queue.put_nowait, event)

    result = await command_handler.run_workflow_raw(uid, workflow_id, run_id=run_id, on_progress=on_progress)

    if result.get("code") != 0:
        # 启动失败，清理进度通道
        _progress_channels.pop(run_id, None)

    return result
