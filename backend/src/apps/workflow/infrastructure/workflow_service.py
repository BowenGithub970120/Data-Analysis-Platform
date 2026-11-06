"""
工作流服务层
============

薄服务层，桥接 workflow_router 和 WorkflowExecutor 模块。
提供工作流 CRUD、运行触发、结果查询等业务逻辑。

并发控制：
- 全局最多 3 个工作流同时运行（executor 层 Semaphore）
- 每用户最多 2 个工作流同时运行（服务层 _per_user_running 计数器）

Q-P1.1 阻塞收敛（2026-10-26）：原 17 个 async 方法在事件循环内直接调
``get_sync_session()`` 做同步 DB I/O，会阻塞整个 worker。本批把每个方法的 DB
段抽成 ``_*_sync`` 同步辅助，经 ``run_in_threadpool`` 移出事件循环。

特例（仅 offload DB 段，事件循环侧逻辑不动）：
- ``run_workflow``：并发计数 / ``asyncio.create_task`` 后台执行必须留在事件循环，
  只把「建 run_orm」DB 段 offload；
- ``validate_workflow`` / ``get_queue_status``：引擎校验 / 模块级计数器在事件循环侧，
  只 offload 其 DB 查询段。
"""

import asyncio
import json
import logging
import uuid
from collections import defaultdict
from collections.abc import Callable
from datetime import datetime

from starlette.concurrency import run_in_threadpool

from backend.src.apps.workflow.infrastructure import nodes as _builtin_nodes  # noqa: F401
from backend.src.apps.workflow.infrastructure.engine.executor import WorkflowExecutor
from backend.src.apps.workflow.infrastructure.engine.node_loader import load_all_nodes
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import (
    ALL_WORK_NODES,
    ensure_nodes_registered,
)
from backend.src.db.engine import get_sync_session
from backend.src.db.models.workflow import WorkflowNodeOutputORM, WorkflowORM, WorkflowRunORM
from backend.src.db.models.workflow_log import WorkflowLogORM

logger = logging.getLogger(__name__)

# 装配期自检（ADR-055）：内置节点由 nodes 包的显式 import 注册；注册表为空 → 启动失败。
# 历史故障：注册表恒空导致 41 个节点全部不可达，而端点仍返回 200 + data: [].
_REGISTERED_NODE_COUNT = ensure_nodes_registered()
# 可选依赖缺失（lightgbm/torch 等）已在 nodes 层逐条按 WARNING 提示，属环境差异；
# 这里只汇总为 INFO，避免把「装上依赖即可」的项升级成 ERROR 误导值班。
# FAILED_NODE_MODULES 记录全部失败（诊断用），真实代码装配错误才打 ERROR。
_failed = _builtin_nodes.FAILED_NODE_MODULES
_optional = set(_builtin_nodes.MISSING_OPTIONAL_NODES)
_real_failures = {name: reason for name, reason in _failed.items() if name not in _optional}
if _optional:
    logger.info(
        "[workflow] %d 个可选节点未启用（缺少依赖，环境差异非代码缺陷）: %s",
        len(_optional),
        ", ".join(sorted(_optional)),
    )
if _real_failures:
    logger.error(
        "[workflow] %d 个内置节点模块加载失败（对应节点不可用）: %s",
        len(_real_failures),
        ", ".join(sorted(_real_failures)),
    )
logger.info("[workflow] 已注册内置工作流节点 %d 个", _REGISTERED_NODE_COUNT)

# 模块级单例
_executor = WorkflowExecutor()

# 每用户同时运行的工作流计数器
_per_user_running: dict[str, int] = defaultdict(int)

# 每用户最大并发数
_MAX_PER_USER = 2


def _log_task_exception(task: asyncio.Task) -> None:
    """asyncio task 异常回调：防止 fire-and-forget 任务静默失败"""
    try:
        task.result()
    except asyncio.CancelledError:
        pass
    except Exception:
        logger.exception("WorkflowService: 后台任务异常, task=%s", task.get_name())


# ── Q-P1.1 阻塞收敛：以下 _*_sync 为原 async 方法内同步 DB I/O 的 offload 版本 ──
# 经 run_in_threadpool 在 worker 线程执行，不再阻塞事件循环。


def _create_workflow_sync(user_id: str, name: str, description: str, graph_json: str) -> dict:
    with get_sync_session() as db:
        orm = WorkflowORM(
            user_id=user_id,
            name=name,
            description=description,
            graph_json=graph_json,
        )
        db.add(orm)
        db.flush()
        result = orm.to_dict()
    logger.info("WorkflowService.create_workflow: user_id=%s, workflow_id=%s", user_id, result.get("id"))
    return {"code": 0, "data": result, "message": "created"}


def _get_workflow_sync(user_id: str, workflow_id: str) -> dict:
    with get_sync_session() as db:
        orm = db.query(WorkflowORM).filter(WorkflowORM.id == workflow_id, WorkflowORM.user_id == user_id).first()
        if orm is None:
            return {"code": 1, "data": None, "message": "workflow not found"}
        result = orm.to_dict()
    return {"code": 0, "data": result, "message": "ok"}


def _update_workflow_sync(user_id: str, workflow_id: str, payload: dict) -> dict:
    with get_sync_session() as db:
        orm = db.query(WorkflowORM).filter(WorkflowORM.id == workflow_id, WorkflowORM.user_id == user_id).first()
        if orm is None:
            return {"code": 1, "data": None, "message": "workflow not found"}

        if "name" in payload:
            orm.name = payload["name"]
        if "description" in payload:
            orm.description = payload["description"]
        if "graph_json" in payload:
            orm.graph_json = payload["graph_json"]
            orm.version += 1

        orm.updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        db.flush()
        result = orm.to_dict()
    logger.info("WorkflowService.update_workflow: workflow_id=%s, version=%d", workflow_id, result.get("version", 0))
    return {"code": 0, "data": result, "message": "updated"}


def _delete_workflow_sync(user_id: str, workflow_id: str) -> dict:
    with get_sync_session() as db:
        orm = db.query(WorkflowORM).filter(WorkflowORM.id == workflow_id, WorkflowORM.user_id == user_id).first()
        if orm is None:
            return {"code": 1, "data": None, "message": "workflow not found"}
        db.delete(orm)
    logger.info("WorkflowService.delete_workflow: workflow_id=%s", workflow_id)
    return {"code": 0, "data": None, "message": "deleted"}


def _list_workflows_sync(user_id: str, limit: int, offset: int) -> dict:
    with get_sync_session() as db:
        query = db.query(WorkflowORM).filter(WorkflowORM.user_id == user_id).order_by(WorkflowORM.updated_at.desc())
        total = query.count()
        items = query.offset(offset).limit(limit).all()
        data = {
            "total": total,
            "items": [item.to_dict() for item in items],
        }
    return {"code": 0, "data": data, "message": "ok"}


def _copy_workflow_sync(user_id: str, workflow_id: str, new_name: str | None) -> dict:
    with get_sync_session() as db:
        orm = (
            db.query(WorkflowORM)
            .filter(
                WorkflowORM.id == workflow_id,
                WorkflowORM.user_id == user_id,
            )
            .first()
        )
        if orm is None:
            return {"code": 1, "data": None, "message": "workflow not found"}

        name = new_name or f"{orm.name} - 副本"
        new_orm = WorkflowORM(
            user_id=user_id,
            name=name,
            description=orm.description,
            graph_json=orm.graph_json,
            version=1,
        )
        db.add(new_orm)
        db.flush()
        result = new_orm.to_dict()
    logger.info(
        "WorkflowService.copy_workflow: user_id=%s, from=%s to=%s",
        user_id,
        workflow_id,
        result.get("id"),
    )
    return {"code": 0, "data": result, "message": "copied"}


def _save_as_template_sync(
    user_id: str,
    workflow_id: str,
    template_name: str,
    description: str | None,
) -> dict:
    with get_sync_session() as db:
        orm = (
            db.query(WorkflowORM)
            .filter(
                WorkflowORM.id == workflow_id,
                WorkflowORM.user_id == user_id,
            )
            .first()
        )
        if orm is None:
            return {"code": 1, "data": None, "message": "workflow not found"}

        name = template_name or orm.name
        new_orm = WorkflowORM(
            user_id=user_id,
            name=name,
            description=description or orm.description,
            graph_json=orm.graph_json,
            version=1,
            is_template=1,
        )
        db.add(new_orm)
        db.flush()
        result = new_orm.to_dict()
    logger.info(
        "WorkflowService.save_as_template: user_id=%s, workflow_id=%s, template_id=%s",
        user_id,
        workflow_id,
        result.get("id"),
    )
    return {"code": 0, "data": result, "message": "saved as template"}


def _list_templates_sync(user_id: str, limit: int, offset: int) -> dict:
    with get_sync_session() as db:
        query = (
            db.query(WorkflowORM)
            .filter(WorkflowORM.user_id == user_id, WorkflowORM.is_template == 1)
            .order_by(WorkflowORM.updated_at.desc())
        )
        total = query.count()
        items = query.offset(offset).limit(limit).all()
        data = {
            "total": total,
            "items": [item.to_dict() for item in items],
        }
    return {"code": 0, "data": data, "message": "ok"}


def _get_workflow_orm_sync(workflow_id: str, user_id: str):
    """仅查 WorkflowORM（供 validate_workflow 在事件循环侧做引擎校验）。"""
    with get_sync_session() as db:
        return db.query(WorkflowORM).filter(WorkflowORM.id == workflow_id, WorkflowORM.user_id == user_id).first()


def _get_queue_counts_sync(user_id: str):
    """返回 (running_count, queued_count)，供 get_queue_status。"""
    with get_sync_session() as db:
        running_count = (
            db.query(WorkflowRunORM)
            .filter(
                WorkflowRunORM.user_id == user_id,
                WorkflowRunORM.status == "running",
            )
            .count()
        )
        queued_count = (
            db.query(WorkflowRunORM)
            .filter(
                WorkflowRunORM.user_id == user_id,
                WorkflowRunORM.status == "queued",
            )
            .count()
        )
    return running_count, queued_count


def _list_workflow_logs_sync(
    user_id: str,
    run_id: str,
    level: str | None,
    limit: int,
    offset: int,
) -> dict:
    with get_sync_session() as db:
        run_orm = (
            db.query(WorkflowRunORM)
            .filter(
                WorkflowRunORM.id == run_id,
                WorkflowRunORM.user_id == user_id,
            )
            .first()
        )
        if run_orm is None:
            return {"code": 1, "data": None, "message": "run not found"}

        query = db.query(WorkflowLogORM).filter(
            WorkflowLogORM.run_id == run_id,
        )

        if level:
            query = query.filter(WorkflowLogORM.level == level.upper())

        query = query.order_by(WorkflowLogORM.timestamp.asc())

        total = query.count()
        items = query.offset(offset).limit(limit).all()
        data = {
            "total": total,
            "items": [item.to_dict() for item in items],
        }
    return {"code": 0, "data": data, "message": "ok"}


def _create_run_orm_sync(workflow_id: str, user_id: str, run_id: str, parameters_snapshot: str | None) -> bool:
    """run_workflow 的 DB 段：检查工作流存在 + 建 run_orm。返回是否存在。"""
    with get_sync_session() as db:
        workflow_orm = db.query(WorkflowORM).filter(WorkflowORM.id == workflow_id).first()
        if workflow_orm is None:
            return False
        run_orm = WorkflowRunORM(
            id=run_id,
            workflow_id=workflow_id,
            user_id=user_id,
            status="queued",
            parameters_snapshot=parameters_snapshot,
        )
        db.add(run_orm)
        db.flush()
        return True


def _cancel_workflow_run_check_sync(user_id: str, run_id: str) -> str:
    """返回 'ok' / 'not_found' / 'invalid:<status>'。"""
    with get_sync_session() as db:
        run_orm = (
            db.query(WorkflowRunORM)
            .filter(
                WorkflowRunORM.id == run_id,
                WorkflowRunORM.user_id == user_id,
            )
            .first()
        )
        if run_orm is None:
            return "not_found"
        if run_orm.status not in ("running", "queued"):
            return f"invalid:{run_orm.status}"
    return "ok"


def _list_workflow_runs_sync(
    user_id: str,
    workflow_id: str,
    limit: int,
    offset: int,
) -> dict:
    with get_sync_session() as db:
        query = (
            db.query(WorkflowRunORM)
            .filter(
                WorkflowRunORM.workflow_id == workflow_id,
                WorkflowRunORM.user_id == user_id,
            )
            .order_by(WorkflowRunORM.started_at.desc())
        )
        total = query.count()
        items = query.offset(offset).limit(limit).all()
        data = {
            "total": total,
            "items": [item.to_dict() for item in items],
        }
    return {"code": 0, "data": data, "message": "ok"}


def _get_run_status_sync(user_id: str, run_id: str) -> dict:
    with get_sync_session() as db:
        run_orm = (
            db.query(WorkflowRunORM).filter(WorkflowRunORM.id == run_id, WorkflowRunORM.user_id == user_id).first()
        )
        if run_orm is None:
            return {"code": 1, "data": None, "message": "run not found"}

        node_outputs = db.query(WorkflowNodeOutputORM).filter(WorkflowNodeOutputORM.run_id == run_id).all()
        data = {
            **run_orm.to_dict(),
            "node_outputs": [o.to_dict() for o in node_outputs],
        }
    return {"code": 0, "data": data, "message": "ok"}


def _get_run_status_simple_sync(run_id: str):
    with get_sync_session() as db:
        run_orm = db.query(WorkflowRunORM).filter(WorkflowRunORM.id == run_id).first()
        if run_orm is None:
            return None
        return {"id": run_orm.id, "status": run_orm.status}


class WorkflowService:
    """工作流服务

    负责工作流的 CRUD、运行触发、结果查询等业务逻辑编排。
    调用 WorkflowExecutor 模块完成核心执行。
    """

    async def create_workflow(self, user_id: str, payload: dict) -> dict:
        """创建工作流"""
        name = payload.get("name", "未命名工作流")
        description = payload.get("description", "")
        graph_json = payload.get("graph_json", "{}")

        return await run_in_threadpool(_create_workflow_sync, user_id, name, description, graph_json)

    async def get_workflow(self, user_id: str, workflow_id: str) -> dict:
        """获取工作流详情"""
        return await run_in_threadpool(_get_workflow_sync, user_id, workflow_id)

    async def update_workflow(self, user_id: str, workflow_id: str, payload: dict) -> dict:
        """更新工作流"""
        return await run_in_threadpool(_update_workflow_sync, user_id, workflow_id, payload)

    async def delete_workflow(self, user_id: str, workflow_id: str) -> dict:
        """删除工作流"""
        return await run_in_threadpool(_delete_workflow_sync, user_id, workflow_id)

    async def list_workflows(self, user_id: str, limit: int, offset: int) -> dict:
        """列出用户的工作流"""
        return await run_in_threadpool(_list_workflows_sync, user_id, limit, offset)

    # ── N5: 工作流复制/模板 ──────────────────────────────────────────

    async def copy_workflow(self, user_id: str, workflow_id: str, new_name: str | None) -> dict:
        """复制工作流（深拷贝节点+边，新 version=1）"""
        return await run_in_threadpool(_copy_workflow_sync, user_id, workflow_id, new_name)

    async def save_as_template(
        self,
        user_id: str,
        workflow_id: str,
        template_name: str,
        description: str | None,
    ) -> dict:
        """将工作流保存为模板"""
        return await run_in_threadpool(_save_as_template_sync, user_id, workflow_id, template_name, description)

    async def list_templates(self, user_id: str, limit: int, offset: int) -> dict:
        """列出用户的模板工作流"""
        return await run_in_threadpool(_list_templates_sync, user_id, limit, offset)

    # ── N2: 运行前校验 ─────────────────────────────────────────────

    async def validate_workflow(self, user_id: str, workflow_id: str) -> dict:
        """校验工作流配置是否合法（不执行）"""
        orm = await run_in_threadpool(_get_workflow_orm_sync, workflow_id, user_id)
        if orm is None:
            return {"code": 1, "data": None, "message": "workflow not found"}

        result = _executor.validate_workflow(workflow_id, user_id)
        return {"code": 0, "data": result, "message": "ok"}

    # ── N7: 执行队列状态 ───────────────────────────────────────────

    async def get_queue_status(self, user_id: str) -> dict:
        """获取执行队列状态"""
        running_count, queued_count = await run_in_threadpool(_get_queue_counts_sync, user_id)

        # 全局运行数：_per_user_running 所有值求和
        global_running = sum(_per_user_running.values())

        return {
            "code": 0,
            "data": {
                "user": {
                    "running": running_count,
                    "queued": queued_count,
                    "max_concurrent": _MAX_PER_USER,
                },
                "global_running": global_running,
            },
            "message": "ok",
        }

    # ── N1: 用户日志 ───────────────────────────────────────────────

    async def list_workflow_logs(
        self,
        user_id: str,
        run_id: str,
        level: str | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> dict:
        """列出工作流运行日志"""
        return await run_in_threadpool(_list_workflow_logs_sync, user_id, run_id, level, limit, offset)

    # ── 运行与状态查询 ─────────────────────────────────────────────

    async def run_workflow(
        self,
        user_id: str,
        workflow_id: str,
        parameters: dict | None = None,
        run_id: str | None = None,
        on_progress: Callable[[dict], None] | None = None,
    ) -> dict:
        """运行工作流（异步执行，通过 run_in_executor 避免阻塞事件循环）

        启动后立即返回 run_id，工作流在后台异步执行。
        通过 on_progress 回调实时推送执行进度。
        """
        logger.info("WorkflowService.run_workflow: user_id=%s, workflow_id=%s", user_id, workflow_id)

        # 检查用户级并发限制
        if _per_user_running[user_id] >= _MAX_PER_USER:
            return {
                "code": 1,
                "message": f"您已有{_MAX_PER_USER}个工作流正在运行，请等待完成后再试",
            }

        # 构造参数快照
        parameters_snapshot = json.dumps(parameters, ensure_ascii=False) if parameters else None

        # 生成 run_id（若调用方未提供）
        if run_id is None:
            run_id = uuid.uuid4().hex

        # 先创建 run_orm（status=queued），确保立即有记录可查（DB I/O 移出事件循环）
        created = await run_in_threadpool(_create_run_orm_sync, workflow_id, user_id, run_id, parameters_snapshot)
        if not created:
            return {"code": 1, "message": "工作流不存在"}

        # 更新用户并发计数
        _per_user_running[user_id] += 1

        # 后台异步执行工作流（fire-and-forget）
        async def _run_and_cleanup() -> None:
            """后台执行工作流并在完成时释放并发计数"""
            try:
                await _executor.async_execute_workflow(
                    workflow_id=workflow_id,
                    user_id=user_id,
                    parameters_snapshot=parameters_snapshot,
                    run_id=run_id,
                    on_progress=on_progress,
                )
            except Exception as e:
                logger.error("WorkflowService: 工作流执行异常, run_id=%s, error=%s", run_id, e)
            finally:
                _per_user_running[user_id] = max(0, _per_user_running[user_id] - 1)

        task = asyncio.create_task(_run_and_cleanup())
        # 保存引用防止被GC，添加异常回调防止静默失败
        task.add_done_callback(_log_task_exception)

        return {"code": 0, "data": {"run_id": run_id}, "message": "started"}

    async def cancel_workflow_run(self, user_id: str, run_id: str) -> dict:
        """取消工作流运行

        只有 running 或 queued 状态的工作流可取消，且只能取消自己的。
        """
        status = await run_in_threadpool(_cancel_workflow_run_check_sync, user_id, run_id)
        if status == "not_found":
            return {"code": 1, "message": "运行记录不存在"}
        if status.startswith("invalid:"):
            return {"code": 1, "message": f"当前状态为 {status.split(':', 1)[1]}，无法取消"}

        # 请求取消（模块级，非 DB）
        WorkflowExecutor.request_cancel(run_id)

        logger.info("WorkflowService.cancel_workflow_run: run_id=%s, user_id=%s", run_id, user_id)
        return {"code": 0, "data": {"run_id": run_id}, "message": "取消请求已发送"}

    async def list_workflow_runs(
        self,
        user_id: str,
        workflow_id: str,
        limit: int = 20,
        offset: int = 0,
    ) -> dict:
        """列出工作流的运行记录"""
        return await run_in_threadpool(_list_workflow_runs_sync, user_id, workflow_id, limit, offset)

    async def get_run_status(self, user_id: str, run_id: str) -> dict:
        """获取工作流运行状态"""
        return await run_in_threadpool(_get_run_status_sync, user_id, run_id)

    async def get_run_status_simple(self, run_id: str) -> dict | None:
        """获取运行状态（轻量版，不验证 user_id，仅返回 status 字段）

        供 SSE 进度端点检查运行记录是否存在及当前状态。
        """
        return await run_in_threadpool(_get_run_status_simple_sync, run_id)

    async def list_registered_nodes(self) -> dict:
        """列出所有已注册的工作流节点"""
        # 确保节点已加载
        load_all_nodes()

        nodes_info = []
        for name, cls in ALL_WORK_NODES.items():
            info = {
                "name": name,
                "display_name": getattr(cls, "__work_node_display_name__", name),
                "group": getattr(cls, "__work_node_group__", ""),
                "type": getattr(cls, "__work_node_type__", "general"),
                "box_color": getattr(cls, "__work_node_box_color__", "black"),
            }

            # 获取 input/output schema
            input_cls = cls.input_model()
            output_cls = cls.output_model()
            if input_cls is not None:
                try:
                    info["input_schema"] = input_cls.model_json_schema()
                except Exception as _exc:
                    logger.exception("Suppressed error in workflow_service")
                    info["input_schema"] = None
            if output_cls is not None:
                try:
                    info["output_schema"] = output_cls.model_json_schema()
                except Exception as _exc:
                    logger.exception("Suppressed error in workflow_service")
                    info["output_schema"] = None

            nodes_info.append(info)

        return {"code": 0, "data": nodes_info, "message": "ok"}

    async def get_node_schema(self, node_name: str) -> dict:
        """获取单个节点的输入输出 schema"""
        load_all_nodes()

        cls = ALL_WORK_NODES.get(node_name)
        if cls is None:
            return {"code": 1, "data": None, "message": f"node {node_name} not found"}

        info = {
            "name": node_name,
            "display_name": getattr(cls, "__work_node_display_name__", node_name),
            "group": getattr(cls, "__work_node_group__", ""),
            "type": getattr(cls, "__work_node_type__", "general"),
            "box_color": getattr(cls, "__work_node_box_color__", "black"),
        }

        input_cls = cls.input_model()
        output_cls = cls.output_model()
        if input_cls is not None:
            try:
                info["input_schema"] = input_cls.model_json_schema()
            except Exception as _exc:
                logger.exception("Suppressed error in workflow_service")
                info["input_schema"] = None
        if output_cls is not None:
            try:
                info["output_schema"] = output_cls.model_json_schema()
            except Exception as _exc:
                logger.exception("Suppressed error in workflow_service")
                info["output_schema"] = None

        return {"code": 0, "data": info, "message": "ok"}
