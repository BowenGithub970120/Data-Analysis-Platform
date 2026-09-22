"""
WorkflowExecutor — 工作流执行引擎
===================================

从 DB 读取 workflow graph_json → 拓扑排序节点 → 逐节点执行 → 写入 WorkflowNodeOutputORM。
用 data_passthrough 模块处理节点间数据传递。

执行流程：
1. 从 DB 读取 WorkflowORM 获取 graph_json
2. 解析 graph_json 构建节点图
3. 拓扑排序确定执行顺序
4. 逐节点执行：
   a. 从前驱节点输出中获取输入数据
   b. 反序列化输入 → 构造 input_model 实例
   c. 调用 node.run(input)
   d. 序列化输出 → 写入 WorkflowNodeOutputORM
5. 更新 WorkflowRunORM 状态

并发控制：
- 全局 asyncio.Semaphore(3) 限制同时运行的工作流数量
- execute_workflow 保持同步，async_execute_workflow 用 run_in_executor 非阻塞调度

超时机制：
- 每个节点有 timeout 类属性控制单节点执行时限（默认 300s）
- 工作流级超时 workflow_timeout 控制总执行时限（默认 1800s）

进度推送：
- 通过 on_progress 回调实时推送节点执行状态
- 事件类型：workflow_start / node_start / node_complete / node_error / workflow_complete / workflow_failed

任务取消：
- 通过 _cancel_flags 类属性支持用户取消正在运行的工作流
- 在节点循环开头检查取消标志，抛出 WorkflowCancelledError

用户日志：
- 执行过程中双写 WorkflowLogORM（DB）+ logger，用户可通过 API 查看日志
"""

import asyncio
import json
import logging
import time
import uuid
from collections import defaultdict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from datetime import datetime
from typing import Any

from backend.src.apps.workflow.infrastructure.engine.base_node import NodeTimeoutError
from backend.src.apps.workflow.infrastructure.engine.data_passthrough import deserialize_input, serialize_output
from backend.src.apps.workflow.infrastructure.engine.node_loader import load_all_nodes
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import ALL_WORK_NODES
from backend.src.db.engine import get_sync_session
from backend.src.db.models.workflow import WorkflowNodeOutputORM, WorkflowORM, WorkflowRunORM
from backend.src.db.models.workflow_log import WorkflowLogORM

logger = logging.getLogger(__name__)

# 全局并发信号量：最多 3 个工作流同时执行
_semaphore = asyncio.Semaphore(3)


class WorkflowCancelledError(Exception):
    """工作流被用户取消异常

    当用户请求取消正在运行的工作流时，在节点循环中检测到取消标志后抛出。
    """

    pass


def translate_error(e: Exception, node_type: str = "") -> str:
    """将异常翻译为用户友好的错误提示

    Args:
        e: 原始异常
        node_type: 节点类型（用于辅助提示）

    Returns:
        友好的错误消息字符串
    """
    prefix = f"节点 {node_type} " if node_type else ""
    msg = str(e)

    if isinstance(e, KeyError):
        key = msg.strip("'\"")
        return f"{prefix}缺少必要字段：{key}，请检查上游节点输出或节点配置"
    if isinstance(e, ValueError):
        return f"{prefix}参数值无效：{msg}，请检查节点参数设置"
    if isinstance(e, FileNotFoundError):
        return f"{prefix}所需数据文件不存在：{msg}，请确认数据源可用"
    if isinstance(e, ZeroDivisionError):
        return f"{prefix}计算异常：除零错误，请检查输入数据是否包含零值"
    if isinstance(e, TypeError):
        return f"{prefix}数据类型错误：{msg}，请检查输入数据格式"
    if isinstance(e, IndexError):
        return f"{prefix}数据索引越界：{msg}，请检查输入数据是否为空"
    if isinstance(e, (ImportError, ModuleNotFoundError)):
        return f"{prefix}缺少必要依赖：{msg}，请联系管理员"
    if isinstance(e, NodeTimeoutError):
        return msg  # NodeTimeoutError 消息已经是友好格式
    if isinstance(e, WorkflowCancelledError):
        return msg  # WorkflowCancelledError 消息已经是友好格式
    return f"{prefix}执行出错：{type(e).__name__}: {msg}"


def _write_log(
    db: Any,
    run_id: str,
    level: str,
    message: str,
    node_id: str | None = None,
    node_type: str | None = None,
) -> None:
    """写入工作流日志（DB + logger 双写）

    Args:
        db: SQLAlchemy Session
        run_id: 运行记录 ID
        level: 日志级别（DEBUG/INFO/WARNING/ERROR）
        message: 日志消息
        node_id: 产生日志的节点 ID
        node_type: 产生日志的节点类型
    """
    log_orm = WorkflowLogORM(
        id=uuid.uuid4().hex,
        run_id=run_id,
        node_id=node_id,
        node_type=node_type,
        level=level,
        message=message,
        timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )
    db.add(log_orm)
    db.flush()

    # 双写到 Python logger
    log_msg = f"[run={run_id}] {message}"
    if node_id:
        log_msg = f"[run={run_id}][node={node_id}] {message}"
    if level == "ERROR":
        logger.error(log_msg)
    elif level == "WARNING":
        logger.warning(log_msg)
    elif level == "DEBUG":
        logger.debug(log_msg)
    else:
        logger.info(log_msg)


class WorkflowExecutor:
    """工作流执行引擎

    负责执行工作流图：
    - 从 DB 读取工作流定义
    - 拓扑排序节点
    - 逐节点执行并持久化输出
    - 支持并发限制、超时控制和友好错误提示
    - 支持进度回调实时推送执行状态
    - 支持用户取消正在运行的工作流
    - 支持用户日志双写（DB + logger）
    """

    # 取消标志字典：run_id -> bool
    _cancel_flags: dict[str, bool] = {}

    @classmethod
    def request_cancel(cls, run_id: str) -> None:
        """请求取消指定工作流运行

        Args:
            run_id: 运行记录 ID
        """
        cls._cancel_flags[run_id] = True
        logger.info("WorkflowExecutor: 收到取消请求, run_id=%s", run_id)

    @classmethod
    def is_cancelled(cls, run_id: str) -> bool:
        """检查工作流是否已被请求取消

        Args:
            run_id: 运行记录 ID

        Returns:
            是否已被取消
        """
        return cls._cancel_flags.get(run_id, False)

    def validate_workflow(self, workflow_id: str, user_id: str) -> dict:
        """校验工作流配置是否合法，不执行

        Args:
            workflow_id: 工作流 ID
            user_id: 用户 ID

        Returns:
            {"valid": bool, "errors": [...], "warnings": [...]}
        """
        errors: list[str] = []
        warnings: list[str] = []

        with get_sync_session() as db:
            # 1. 工作流存在性检查
            workflow_orm = db.query(WorkflowORM).filter(WorkflowORM.id == workflow_id).first()
            if workflow_orm is None:
                return {"valid": False, "errors": ["工作流不存在"], "warnings": []}

            # 2. graph_json 格式校验
            try:
                graph = (
                    json.loads(workflow_orm.graph_json)
                    if isinstance(workflow_orm.graph_json, str)
                    else workflow_orm.graph_json
                )
            except (json.JSONDecodeError, TypeError):
                return {"valid": False, "errors": ["工作流图 JSON 格式无效"], "warnings": []}

            if not isinstance(graph, dict):
                return {"valid": False, "errors": ["工作流图结构无效，应为字典"], "warnings": []}

            nodes_list = graph.get("nodes", [])
            edges_list = graph.get("edges", [])

            if not nodes_list:
                errors.append("工作流没有任何节点")

            # 3. 拓扑排序校验（无环路）
            in_degree: dict[str, int] = defaultdict(int)
            adj: dict[str, list[str]] = defaultdict(list)

            for node in nodes_list:
                in_degree.setdefault(node["id"], 0)

            for edge in edges_list:
                source = edge.get("source", "")
                target = edge.get("target", "")
                if source and target:
                    adj[source].append(target)
                    in_degree[target] += 1

            queue = [nid for nid, deg in in_degree.items() if deg == 0]
            sorted_count = 0

            while queue:
                current = queue.pop(0)
                sorted_count += 1
                for target in adj[current]:
                    in_degree[target] -= 1
                    if in_degree[target] == 0:
                        queue.append(target)

            if sorted_count != len(nodes_list):
                errors.append("工作流图中存在环路，无法执行")

            # 确保节点已加载
            load_all_nodes()

            # 构建节点映射
            node_map = {n["id"]: n for n in nodes_list}  # noqa: F841

            # 4. 节点类型检查
            for node_def in nodes_list:
                node_type = node_def.get("type", "")
                if node_type and ALL_WORK_NODES.get(node_type) is None:
                    errors.append(f"节点 {node_def.get('id', '?')} 使用了未知类型 '{node_type}'")

            # 5. 节点参数完整性
            for node_def in nodes_list:
                node_type = node_def.get("type", "")
                node_cls = ALL_WORK_NODES.get(node_type)
                if node_cls is None:
                    continue

                input_cls = node_cls.input_model()
                if input_cls is not None:
                    node_data = node_def.get("data", {})
                    required_fields = [fname for fname, finfo in input_cls.model_fields.items() if finfo.is_required()]
                    # 只检查没有入边连接的必填字段
                    incoming_ports = set()
                    for edge in edges_list:
                        if edge.get("target") == node_def.get("id", ""):
                            target_port = edge.get("targetPort", "")
                            if target_port:
                                incoming_ports.add(target_port)

                    for field_name in required_fields:
                        if field_name not in node_data and field_name not in incoming_ports:
                            errors.append(f"节点 {node_def.get('id', '?')} ({node_type}) 缺少必填参数: {field_name}")

            # 6. 孤立节点警告
            for node_def in nodes_list:
                nid = node_def.get("id", "")
                has_incoming = any(e.get("target") == nid for e in edges_list)
                has_outgoing = any(e.get("source") == nid for e in edges_list)
                if not has_incoming and not has_outgoing and len(nodes_list) > 1:
                    node_type = node_def.get("type", "?")
                    warnings.append(f"节点 {nid} ({node_type}) 是孤立节点，没有输入或输出连接")

            # 7. 数据源连通性：对数据源类节点检查 symbol 字段
            for node_def in nodes_list:
                node_type = node_def.get("type", "")
                if "data" in node_type.lower():
                    node_data = node_def.get("data", {})
                    symbol = node_data.get("symbol", "")
                    if not symbol or (isinstance(symbol, str) and not symbol.strip()):
                        warnings.append(f"节点 {node_def.get('id', '?')} ({node_type}) 的 symbol 字段为空")

        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
        }

    def execute_workflow(
        self,
        workflow_id: str,
        user_id: str,
        parameters_snapshot: str | None = None,
        workflow_timeout: int = 1800,
        run_id: str | None = None,
        on_progress: Callable[[dict], None] | None = None,
    ) -> str:
        """同步执行工作流

        Args:
            workflow_id: 工作流 ID
            user_id: 用户 ID
            parameters_snapshot: 运行时参数快照（JSON 字符串）
            workflow_timeout: 工作流总超时秒数，默认 1800
            run_id: 可选的运行记录 ID（若服务层已创建，则直接使用）
            on_progress: 进度回调函数，接收进度事件字典

        Returns:
            run_id: 运行记录 ID
        """
        if run_id is None:
            run_id = uuid.uuid4().hex

        with get_sync_session() as db:
            # 查找已有运行记录（服务层可能已创建）
            run_orm = db.query(WorkflowRunORM).filter(WorkflowRunORM.id == run_id).first()
            if run_orm is None:
                # 服务层未创建，自行创建
                run_orm = WorkflowRunORM(
                    id=run_id,
                    workflow_id=workflow_id,
                    user_id=user_id,
                    status="queued",
                    parameters_snapshot=parameters_snapshot,
                )
                db.add(run_orm)
                db.flush()

            # 读取工作流定义
            workflow_orm = db.query(WorkflowORM).filter(WorkflowORM.id == workflow_id).first()
            if workflow_orm is None:
                run_orm.status = "failed"
                run_orm.error_msg = f"Workflow {workflow_id} not found"
                run_orm.finished_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                return run_id

            # 更新状态为 running
            run_orm.status = "running"
            run_orm.started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            db.flush()

            try:
                graph = (
                    json.loads(workflow_orm.graph_json)
                    if isinstance(workflow_orm.graph_json, str)
                    else workflow_orm.graph_json
                )
                self._execute_graph(db, run_id, graph, workflow_timeout=workflow_timeout, on_progress=on_progress)
                run_orm.status = "completed"
            except WorkflowCancelledError as e:
                logger.info("WorkflowExecutor: workflow %s cancelled by user", workflow_id)
                run_orm.status = "cancelled"
                run_orm.error_msg = str(e)
            except Exception as e:
                logger.error("WorkflowExecutor: workflow %s failed: %s", workflow_id, e)
                run_orm.status = "failed"
                run_orm.error_msg = translate_error(e)
            finally:
                # 清理取消标志
                self._cancel_flags.pop(run_id, None)

            run_orm.finished_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        return run_id

    async def async_execute_workflow(
        self,
        workflow_id: str,
        user_id: str,
        parameters_snapshot: str | None = None,
        workflow_timeout: int = 1800,
        run_id: str | None = None,
        on_progress: Callable[[dict], None] | None = None,
    ) -> str:
        """异步执行工作流，通过 run_in_executor 避免阻塞事件循环

        Args:
            workflow_id: 工作流 ID
            user_id: 用户 ID
            parameters_snapshot: 运行时参数快照（JSON 字符串）
            workflow_timeout: 工作流总超时秒数，默认 1800
            run_id: 可选的运行记录 ID（若服务层已创建，则直接使用）
            on_progress: 进度回调函数，接收进度事件字典

        Returns:
            run_id: 运行记录 ID
        """
        async with _semaphore:
            loop = asyncio.get_running_loop()
            result_run_id = await loop.run_in_executor(
                None,
                self.execute_workflow,
                workflow_id,
                user_id,
                parameters_snapshot,
                workflow_timeout,
                run_id,
                on_progress,
            )
        return result_run_id

    def _execute_graph(
        self,
        db: Any,
        run_id: str,
        graph: dict,
        workflow_timeout: int = 1800,
        on_progress: Callable[[dict], None] | None = None,
    ) -> None:
        """执行工作流图

        Args:
            db: SQLAlchemy Session
            run_id: 运行记录 ID
            graph: 工作流图定义，格式：
                {
                    "nodes": [
                        {"id": "node1", "type": "CodeControl", "data": {...}},
                        ...
                    ],
                    "edges": [
                        {"source": "node1", "target": "node2", "sourcePort": "code", "targetPort": "input"},
                        ...
                    ]
                }
            workflow_timeout: 工作流总超时秒数
            on_progress: 进度回调函数，接收进度事件字典

        Raises:
            NodeTimeoutError: 节点执行超时
            TimeoutError: 工作流总执行时间超限
            WorkflowCancelledError: 工作流被用户取消
        """
        nodes_list = graph.get("nodes", [])
        edges_list = graph.get("edges", [])

        # 构建节点映射
        node_map = {n["id"]: n for n in nodes_list}

        # 构建邻接表和入度表
        in_degree: dict[str, int] = defaultdict(int)
        adj: dict[str, list[tuple[str, dict]]] = defaultdict(list)

        for node in nodes_list:
            in_degree.setdefault(node["id"], 0)

        for edge in edges_list:
            source = edge["source"]
            target = edge["target"]
            adj[source].append((target, edge))
            in_degree[target] += 1

        # 拓扑排序 (Kahn's algorithm)
        queue = [nid for nid, deg in in_degree.items() if deg == 0]
        sorted_nodes: list[str] = []

        while queue:
            current = queue.pop(0)
            sorted_nodes.append(current)
            for target, _ in adj[current]:
                in_degree[target] -= 1
                if in_degree[target] == 0:
                    queue.append(target)

        if len(sorted_nodes) != len(nodes_list):
            raise ValueError("工作流图中存在环路，无法拓扑排序")

        logger.info("WorkflowExecutor: 拓扑排序完成，执行顺序: %s", sorted_nodes)

        # 计算可执行节点数（排除未知类型）
        total_nodes = sum(1 for nid in sorted_nodes if ALL_WORK_NODES.get(node_map[nid].get("type", "")) is not None)

        # 节点输出缓存: node_id -> serialized payload dict
        node_outputs: dict[str, dict] = {}

        # 工作流级超时：累计执行时间
        workflow_start_time = time.monotonic()
        _node_thread_pool = ThreadPoolExecutor(max_workers=1)

        # 已执行节点计数器
        executed_idx = 0

        # 发送 workflow_start 事件
        if on_progress:
            on_progress(
                {
                    "event": "workflow_start",
                    "run_id": run_id,
                    "timestamp": datetime.now().isoformat(),
                }
            )

        # 写入工作流开始日志
        _write_log(db, run_id, "INFO", f"工作流开始执行，共 {total_nodes} 个节点")

        try:
            # 逐节点执行
            for node_id in sorted_nodes:
                # 取消检查
                if self.is_cancelled(run_id):
                    raise WorkflowCancelledError("工作流已被用户取消")

                # 检查工作流总超时
                elapsed = time.monotonic() - workflow_start_time
                if elapsed > workflow_timeout:
                    raise TimeoutError(f"工作流总执行时间超过{workflow_timeout}秒（已执行{int(elapsed)}秒）")

                node_def = node_map[node_id]
                node_type = node_def.get("type", "")
                node_data = node_def.get("data", {})

                # 查找节点类
                node_cls = ALL_WORK_NODES.get(node_type)
                if node_cls is None:
                    logger.warning("WorkflowExecutor: 未知节点类型 %s, 跳过", node_type)
                    continue

                executed_idx += 1

                # 写入节点开始日志
                _write_log(db, run_id, "INFO", f"开始执行节点 {node_type} ({node_id})", node_id, node_type)

                # 发送 node_start 事件
                if on_progress:
                    on_progress(
                        {
                            "event": "node_start",
                            "run_id": run_id,
                            "node_id": node_id,
                            "node_type": node_type,
                            "progress": f"{executed_idx}/{total_nodes}",
                            "timestamp": datetime.now().isoformat(),
                        }
                    )

                try:
                    # 收集输入数据
                    input_data = self._collect_input_data(node_id, edges_list, node_outputs, node_cls)

                    # 合并节点定义中的 data 字段作为默认值
                    for key, value in node_data.items():
                        if key not in input_data:
                            input_data[key] = value

                    # 构造 input_model 实例
                    input_cls = node_cls.input_model()
                    if input_cls is not None:
                        input_instance = input_cls(**input_data)
                    else:
                        input_instance = None

                    # 执行节点（带超时控制）
                    node_instance = node_cls()
                    node_timeout = getattr(node_cls, "timeout", 300)
                    logger.info("WorkflowExecutor: 执行节点 %s (%s), timeout=%ds", node_id, node_type, node_timeout)

                    future = _node_thread_pool.submit(node_instance.run, input_instance)
                    try:
                        output_instance = future.result(timeout=node_timeout)
                    except FuturesTimeoutError:
                        # 节点超时
                        raise NodeTimeoutError(f"节点 {node_type} 执行超时（超过{node_timeout}秒）")

                    # 序列化输出
                    if output_instance is not None:
                        output_dict = output_instance.model_dump()
                        payload = serialize_output(output_dict, run_id, node_id)
                    else:
                        payload = {"type": "json", "data": "null"}

                    # 缓存输出
                    node_outputs[node_id] = payload

                    # 持久化节点输出
                    output_orm = WorkflowNodeOutputORM(
                        id=uuid.uuid4().hex,
                        run_id=run_id,
                        node_id=node_id,
                        output_json=json.dumps(payload, default=str, ensure_ascii=False),
                        output_type=payload.get("type", "json"),
                    )
                    db.add(output_orm)
                    db.flush()

                    # 写入节点完成日志
                    _write_log(db, run_id, "INFO", f"节点 {node_type} 执行完成", node_id, node_type)

                    # 发送 node_complete 事件
                    if on_progress:
                        on_progress(
                            {
                                "event": "node_complete",
                                "run_id": run_id,
                                "node_id": node_id,
                                "node_type": node_type,
                                "progress": f"{executed_idx}/{total_nodes}",
                                "timestamp": datetime.now().isoformat(),
                            }
                        )

                except Exception as e:
                    # 写入节点失败日志
                    _write_log(
                        db,
                        run_id,
                        "ERROR",
                        f"节点 {node_type} 执行失败: {translate_error(e, node_type)}",
                        node_id,
                        node_type,
                    )

                    # 发送 node_error 事件
                    if on_progress:
                        on_progress(
                            {
                                "event": "node_error",
                                "run_id": run_id,
                                "node_id": node_id,
                                "node_type": node_type,
                                "progress": f"{executed_idx}/{total_nodes}",
                                "timestamp": datetime.now().isoformat(),
                            }
                        )
                    raise

            # 写入工作流完成日志
            _write_log(db, run_id, "INFO", "工作流执行完成")

            # 发送 workflow_complete 事件
            if on_progress:
                on_progress(
                    {
                        "event": "workflow_complete",
                        "run_id": run_id,
                        "timestamp": datetime.now().isoformat(),
                    }
                )

        except WorkflowCancelledError:
            # 写入工作流取消日志
            _write_log(db, run_id, "WARNING", "工作流已被用户取消")

            # 发送 workflow_failed 事件（取消）
            if on_progress:
                on_progress(
                    {
                        "event": "workflow_failed",
                        "run_id": run_id,
                        "timestamp": datetime.now().isoformat(),
                        "reason": "cancelled",
                    }
                )
            raise
        except Exception as e:
            # 写入工作流失败日志
            _write_log(db, run_id, "ERROR", f"工作流执行失败: {translate_error(e)}")

            # 发送 workflow_failed 事件
            if on_progress:
                on_progress(
                    {
                        "event": "workflow_failed",
                        "run_id": run_id,
                        "timestamp": datetime.now().isoformat(),
                    }
                )
            raise
        finally:
            _node_thread_pool.shutdown(wait=False)

        logger.info("WorkflowExecutor: 工作流执行完成, run_id=%s", run_id)

    def _collect_input_data(
        self, node_id: str, edges_list: list[dict], node_outputs: dict[str, dict], node_cls: type
    ) -> dict:
        """从前驱节点输出中收集输入数据

        Args:
            node_id: 当前节点 ID
            edges_list: 边列表
            node_outputs: 已执行节点的输出缓存
            node_cls: 当前节点类

        Returns:
            输入数据字典
        """
        input_data: dict = {}

        for edge in edges_list:
            if edge["target"] != node_id:
                continue

            source_id = edge["source"]
            source_port = edge.get("sourcePort", "")
            target_port = edge.get("targetPort", "")

            if source_id not in node_outputs:
                logger.warning("WorkflowExecutor: 前驱节点 %s 输出缺失，跳过", source_id)
                continue

            # 反序列化前驱输出
            source_payload = node_outputs[source_id]
            source_output = deserialize_input(source_payload)

            # 提取对应端口的值
            if isinstance(source_output, dict):
                value = source_output.get(source_port, source_output)
            else:
                value = source_output

            # 映射到目标端口
            target_key = target_port if target_port else source_port
            if target_key:
                input_data[target_key] = value
            else:
                # 如果没有目标端口名，尝试用第一个匹配的输入字段
                if hasattr(node_cls, "input_model") and node_cls.input_model() is not None:
                    fields = node_cls.input_model().model_fields
                    unset_fields = [f for f in fields if f not in input_data]
                    if unset_fields:
                        input_data[unset_fields[0]] = value

        return input_data
